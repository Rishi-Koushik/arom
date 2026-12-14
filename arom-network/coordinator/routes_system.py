"""Clock, presets, network, events, ledger, AI and demo controls (CONTRACT §8)."""
from __future__ import annotations

import json
import logging

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, StreamingResponse

from coordinator import views
from coordinator.deps import ctx_of, json_body, require_demo
from coordinator.errors import APIError
from coordinator.fallbacks import BUILTIN_PRESETS
from shared.config import ROOT
from shared.privacy import mask_name

log = logging.getLogger("coordinator.system")
router = APIRouter(prefix="/api")

DEMO_ACTIONS = ("offline", "online", "tamper", "bitrot", "wipe")


# ------------------------------------------------------------------ clock

@router.get("/clock")
async def get_clock(request: Request):
    ctx = ctx_of(request)
    # CONTRACT-CHANGES #10: hosts read demo_mode here and refuse their damaging demo switches outside demo mode.
    return {**ctx.clock.snapshot(), "demo_mode": bool(ctx.config.get("demo_mode"))}


@router.post("/clock")
async def set_clock(request: Request):
    require_demo(request)
    ctx = ctx_of(request)
    body = await json_body(request)
    try:
        speed = body.get("speed")
        if speed is not None and (isinstance(speed, bool) or not isinstance(speed, (int, float)) or speed <= 0):
            raise ValueError("speed must be a positive number")
        paused = body.get("paused")
        if paused is not None and not isinstance(paused, bool):
            raise ValueError("paused must be true or false")
        ctx.clock.set(speed=speed, sim_now=body.get("sim_now"), paused=paused)
        adv = body.get("advance_sim_minutes")
        if adv is not None:
            if isinstance(adv, bool) or not isinstance(adv, (int, float)) or adv < 0:
                raise ValueError("advance_sim_minutes must be a non-negative number")
            ctx.clock.advance(adv)
    except (ValueError, TypeError) as e:
        raise APIError(400, "BAD_REQUEST", str(e))
    return ctx.clock.snapshot()


# ------------------------------------------------------------------ presets, network, events

@router.get("/presets")
async def presets():
    path = ROOT / "shared" / "presets.json"
    if path.exists():
        try:
            with open(path, encoding="utf-8-sig") as f:
                return json.load(f)
        except ValueError:
            log.exception("shared/presets.json is invalid; serving the built-in copy")
    return BUILTIN_PRESETS


@router.get("/network")
async def network(request: Request):
    ctx = ctx_of(request)
    conn = ctx.db()
    try:
        return views.network(ctx, conn)
    finally:
        conn.close()


@router.get("/events")
async def events(request: Request):
    ctx = ctx_of(request)
    last = request.headers.get("last-event-id") or request.query_params.get("last_event_id")
    try:
        last_id = int(last) if last else None
    except ValueError:
        last_id = None
    return StreamingResponse(ctx.bus.stream(last_id, request.is_disconnected), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


# ------------------------------------------------------------------ ledger

@router.get("/ledger/summary")
async def ledger_summary(request: Request):
    ctx = ctx_of(request)
    summary = ctx.mods.ledger.summary(ctx)
    # No login needed here, and in AROM an account name is an email: show it masked (CONTRACT-CHANGES #8)
    summary["users"] = [dict(u, name=mask_name(u.get("name"))) for u in summary.get("users", [])]
    return summary


@router.get("/ledger/quote")
async def ledger_quote(request: Request, gb: str = ""):
    ctx = ctx_of(request)
    try:
        value = float(gb)
        if value < 0 or value != value:
            raise ValueError
    except ValueError:
        raise APIError(400, "BAD_REQUEST", "gb must be a non-negative number")
    return ctx.mods.ledger.quote(value, ctx.config)


# ------------------------------------------------------------------ AI (501 when module 11 is missing)

def _ai(ctx):
    if ctx.mods.ai is None or not ctx.config.get("ai", {}).get("enabled", False):
        raise APIError(501, "NOT_IMPLEMENTED", "the AI module isn't installed or is turned off")
    return ctx.mods.ai


@router.post("/ai/parse-schedule")
async def ai_parse(request: Request):
    ctx = ctx_of(request)
    ai = _ai(ctx)
    body = await json_body(request)
    text = body.get("text")
    if not isinstance(text, str) or not text.strip():
        raise APIError(400, "BAD_REQUEST", "text is required")
    try:
        return ai.parse_schedule_text(text, ctx.config)
    except ValueError as e:
        raise APIError(400, "BAD_REQUEST", str(e))


@router.get("/ai/predictions")
async def ai_predictions(request: Request):
    ctx = ctx_of(request)
    ai = _ai(ctx)
    if hasattr(ai, "predictions"):
        return ai.predictions(ctx)
    slots = ai.predicted_slots(ctx) or {}
    summaries = ai.insights(ctx) or {}
    return {"providers": {pid: {"slots": s, "observations": None, "summary": summaries.get(pid, "")}
                          for pid, s in slots.items()}}


# ------------------------------------------------------------------ demo controls

@router.post("/demo/providers/{provider_id}/{action}")
async def demo_action(provider_id: str, action: str, request: Request):
    require_demo(request)
    ctx = ctx_of(request)
    if action not in DEMO_ACTIONS:
        raise APIError(400, "BAD_REQUEST", f"action must be one of {', '.join(DEMO_ACTIONS)}")
    conn = ctx.db()
    try:
        row = conn.execute("SELECT url, token FROM providers WHERE id=?", (provider_id,)).fetchone()
    finally:
        conn.close()
    if row is None:
        raise APIError(404, "NOT_FOUND", "unknown provider")
    try:
        r = await ctx.http.post(f"{row['url'].rstrip('/')}/demo/{action}",
                                headers={"X-Provider-Token": row["token"]}, timeout=3.0)
    except Exception as e:
        raise APIError(503, "OFFLINE", f"the host didn't answer ({type(e).__name__})")
    try:
        content = r.json()
    except ValueError:
        content = {"text": r.text}
    return JSONResponse(content, status_code=r.status_code)
