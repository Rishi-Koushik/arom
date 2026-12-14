"""Providers / hosts (CONTRACT §8 Providers)."""
from __future__ import annotations

import asyncio
import hmac
import json
import logging
import os
import secrets
import uuid
from urllib.parse import urlsplit

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response

from coordinator import views
from coordinator.deps import ctx_of, json_body, require_provider
from coordinator.errors import APIError
from coordinator.relay import is_relay, relay_url
from shared.clock import iso_real, iso_sim

log = logging.getLogger("coordinator.providers")
router = APIRouter(prefix="/api/providers")

DEVICE_TYPES = ("laptop", "desktop", "phone", "server")
_exit_tasks: set[asyncio.Task] = set()  # keep references so exit tasks aren't garbage-collected


def host_url(value) -> str:
    """A host's address: http(s)://host:port and nothing else. Register and heartbeat share this check
    (CONTRACT-CHANGES #9), so a moved host can't send anything registration wouldn't accept.
    CONTRACT-CHANGES #11: the word "relay" means "I can't be reached; I'll connect out and fetch my work".
    It comes back as "relay" here and is stored as relay://<provider_id> by the caller."""
    if not isinstance(value, str) or not value.strip():
        raise APIError(400, "BAD_REQUEST", "url is required")
    if value.strip().lower() == "relay":
        return "relay"
    bad = APIError(400, "BAD_REQUEST", "url must look like http://192.168.1.20:9001 (scheme, address and port only)")
    try:
        u = urlsplit(value.strip().rstrip("/"))
        port = u.port
    except ValueError:
        raise bad
    if (u.scheme not in ("http", "https") or not u.hostname or "@" in u.netloc or port is None
            or u.path or u.query or u.fragment):
        raise bad
    return f"{u.scheme}://{u.netloc}"


NETWORK_KEY_ENV = "BZ_NETWORK_KEY"


def require_network_key(request: Request) -> None:
    """CONTRACT-CHANGES #10 (I3): when env BZ_NETWORK_KEY is set, adding a host needs `X-Network-Key` with that
    value. Unset (the LAN default) changes nothing. The key comes only from the environment, never from a file."""
    want = os.environ.get(NETWORK_KEY_ENV, "")
    if not want:
        return
    got = request.headers.get("x-network-key", "")
    if not hmac.compare_digest(got.encode("utf-8"), want.encode("utf-8")):
        raise APIError(403, "BAD_NETWORK_KEY",
                       "this network only accepts hosts that have its network key (X-Network-Key)")


def _validate(ctx, schedule) -> dict:
    try:
        return ctx.mods.placement.validate_schedule(schedule)
    except ValueError as e:
        raise APIError(400, "BAD_REQUEST", f"invalid schedule: {e}")


@router.post("/register")
async def register(request: Request):
    require_network_key(request)   # before anything else, so a stranger learns nothing from the answer
    ctx = ctx_of(request)
    body = await json_body(request)
    for f in ("name", "owner_name", "device_type", "url"):
        if not isinstance(body.get(f), str) or not body[f].strip():
            raise APIError(400, "BAD_REQUEST", f"{f} is required")
    device_type = body["device_type"].strip().lower()
    if device_type not in DEVICE_TYPES:
        raise APIError(400, "BAD_REQUEST", f"device_type must be one of {', '.join(DEVICE_TYPES)}")
    url = host_url(body["url"])
    cap = body.get("capacity_bytes")
    if not isinstance(cap, int) or isinstance(cap, bool) or cap <= 0:
        raise APIError(400, "BAD_REQUEST", "capacity_bytes must be a positive integer")

    schedule_text = body.get("schedule_text")
    if body.get("schedule") is not None:
        schedule = _validate(ctx, body["schedule"])
    elif isinstance(schedule_text, str) and schedule_text.strip():
        if ctx.mods.ai is None or not ctx.config.get("ai", {}).get("enabled", False):
            raise APIError(400, "BAD_REQUEST", "plain-words hours need the AI module; send a schedule instead")
        try:
            parsed = ctx.mods.ai.parse_schedule_text(schedule_text, ctx.config)
        except Exception as e:
            raise APIError(400, "BAD_REQUEST", f"couldn't understand those hours: {e}")
        schedule = _validate(ctx, parsed.get("schedule"))
    else:
        raise APIError(400, "BAD_REQUEST", "send schedule (or schedule_text)")

    provider_id, token = uuid.uuid4().hex, secrets.token_urlsafe(32)
    if url == "relay":
        url = relay_url(provider_id)
    conn = ctx.db()
    try:
        conn.execute(
            "INSERT INTO providers(id, name, owner_name, device_type, url, token, capacity_bytes, schedule_json, "
            "schedule_text, state, reputation, created_at) VALUES (?,?,?,?,?,?,?,?,?,'vetting',?,?)",
            (provider_id, body["name"].strip(), body["owner_name"].strip(), device_type, url, token, cap,
             json.dumps(schedule), schedule_text if isinstance(schedule_text, str) else None,
             float(ctx.config["reputation"]["start"]), iso_real()))
        conn.commit()
        row = conn.execute("SELECT * FROM providers WHERE id=?", (provider_id,)).fetchone()
        info = views.provider_info(ctx, conn, row)
    finally:
        conn.close()
    ctx.emit("provider.registered", info)
    return JSONResponse({"provider_id": provider_id, "provider_token": token, "state": "vetting",
                         "schedule": schedule, "url": url}, status_code=201)


@router.post("/{provider_id}/heartbeat")
async def heartbeat(provider_id: str, request: Request):
    ctx = ctx_of(request)
    row = require_provider(request, provider_id)
    body = await json_body(request)
    used = body.get("used_bytes", row["used_bytes"])
    cap = body.get("capacity_bytes", row["capacity_bytes"])
    if not isinstance(used, int) or used < 0 or not isinstance(cap, int) or cap <= 0:
        raise APIError(400, "BAD_REQUEST", "used_bytes / capacity_bytes must be non-negative integers")
    # CONTRACT-CHANGES #9: a host whose address changed (new Wi-Fi IP from DHCP) says so in its heartbeat
    url = host_url(body["url"]) if body.get("url") is not None else row["url"]
    if url == "relay":
        url = relay_url(provider_id)
    moved = url != row["url"]
    conn = ctx.db()
    try:
        conn.execute("UPDATE providers SET last_seen_real=?, used_bytes=?, capacity_bytes=?, url=? WHERE id=?",
                     (iso_real(), used, cap, url, provider_id))
        conn.commit()
    finally:
        conn.close()
    if moved:
        log.info("host %s moved to %s (was %s)", row["name"], url, row["url"])
        ctx.emit("provider.moved", {"provider_id": provider_id, "name": row["name"], "url": url,
                                    "previous_url": row["url"]})
    return {"ok": True, "sim_now": iso_sim(ctx.clock.now()), "url": url}


# ------------------------------------------------------------------ relay (CONTRACT-CHANGES #11)

@router.post("/{provider_id}/relay/poll")
async def relay_poll(provider_id: str, request: Request):
    """A relay host waits here for work (long poll, up to ~20 s). Answers {"tasks": [...]}; empty means "ask again"."""
    ctx = ctx_of(request)
    row = require_provider(request, provider_id)
    if not is_relay(row["url"]):
        raise APIError(409, "NOT_RELAY", "this host is registered with a direct address; send url \"relay\" "
                                         "in a heartbeat first")
    try:
        wait = float(request.query_params.get("wait", "20"))
    except ValueError:
        wait = 20.0
    # A host that was killed leaves its last poll open on our side; never hand work to a closed connection.
    tasks = await ctx.relay.poll(provider_id, wait=wait, gone=request.is_disconnected)
    return {"tasks": tasks}


@router.get("/{provider_id}/relay/{task_id}/body")
async def relay_body(provider_id: str, task_id: str, request: Request):
    """The bytes the network is sending with a task (for example the copy to store)."""
    ctx = ctx_of(request)
    require_provider(request, provider_id)
    data = ctx.relay.body(provider_id, task_id)
    if data is None:
        raise APIError(404, "NOT_FOUND", "no such task (finished or timed out)")
    return Response(content=data, media_type="application/octet-stream")


@router.post("/{provider_id}/relay/{task_id}/result")
async def relay_result(provider_id: str, task_id: str, request: Request):
    """The host's answer to a task: raw body = the response body; X-Relay-Status = its HTTP status;
    X-Relay-Headers = JSON of the response headers the network may read (Content-Type ...)."""
    ctx = ctx_of(request)
    require_provider(request, provider_id)
    try:
        status = int(request.headers.get("x-relay-status", "502"))
    except ValueError:
        raise APIError(400, "BAD_REQUEST", "X-Relay-Status must be an HTTP status code")
    if not 100 <= status <= 599:
        raise APIError(400, "BAD_REQUEST", "X-Relay-Status must be an HTTP status code")
    try:
        hdrs = json.loads(request.headers.get("x-relay-headers", "{}") or "{}")
        hdrs = {str(k).lower(): str(v) for k, v in hdrs.items()} if isinstance(hdrs, dict) else {}
    except ValueError:
        hdrs = {}
    content = await request.body()
    if not ctx.relay.resolve(provider_id, task_id, status, hdrs, content):
        raise APIError(404, "NOT_FOUND", "no such task (finished or timed out)")
    return {"ok": True}


@router.put("/{provider_id}/schedule")
async def set_schedule(provider_id: str, request: Request):
    ctx = ctx_of(request)
    require_provider(request, provider_id)
    body = await json_body(request)
    schedule = _validate(ctx, body.get("schedule"))
    conn = ctx.db()
    try:
        conn.execute("UPDATE providers SET schedule_json=? WHERE id=?", (json.dumps(schedule), provider_id))
        conn.commit()
    finally:
        conn.close()
    return {"schedule": schedule}


@router.post("/{provider_id}/exit")
async def exit_(provider_id: str, request: Request):
    ctx = ctx_of(request)
    row = require_provider(request, provider_id)
    if row["state"] == "exited":
        return {"ok": True}

    async def run():
        try:
            await ctx.mods.integrity.request_exit(ctx, provider_id)
        except Exception:
            log.exception("request_exit failed for %s", provider_id)
        conn = ctx.db()
        try:
            conn.execute("UPDATE providers SET state='exited' WHERE id=?", (provider_id,))
            conn.commit()
        finally:
            conn.close()
        ctx.provider_event(provider_id, "graceful_exit")

    task = asyncio.create_task(run())
    _exit_tasks.add(task)
    task.add_done_callback(_exit_tasks.discard)
    return {"ok": True}


@router.get("")
async def list_providers(request: Request):
    ctx = ctx_of(request)
    conn = ctx.db()
    try:
        return {"providers": views.all_providers(ctx, conn)}
    finally:
        conn.close()
