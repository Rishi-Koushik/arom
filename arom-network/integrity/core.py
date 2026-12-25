"""Module 03: delivery, audits, liveness, repair, graceful exit (CONTRACT §7, §11.3, §16; integrity README).

Golden rule: a host that is off during its DECLARED off-hours (offline_expected) is never penalised.
"""
from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import logging
import random
import secrets
import time
from datetime import timedelta

from shared import merkle
from shared.clock import iso_real, iso_sim, parse_iso

from . import receipts

log = logging.getLogger("integrity")

GOOD = ("stored", "pending", "suspect")  # still "holding" the file (suspect = maybe back soon)


# ---------------------------------------------------------------- per-context state

class _State:
    def __init__(self):
        self.inflight: set[tuple[str, str]] = set()          # (file_id, provider_id) being delivered
        self.repairs: dict[tuple[str, str], str | None] = {}  # (file_id, new_pid) -> lost pid
        self.file_status: dict[str, tuple] = {}
        self.gap_warned: dict[str, str] = {}
        self.audit_inflight: set[tuple[str, str]] = set()
        self.tasks: set[asyncio.Task] = set()


def _state(ctx) -> _State:
    st = getattr(ctx, "_integrity_state", None)
    if st is None:
        st = _State()
        ctx._integrity_state = st
    return st


def _placement(ctx):
    mods = getattr(ctx, "mods", None)
    if mods is not None and getattr(mods, "placement", None) is not None:
        return mods.placement
    import placement
    return placement


def _spawn(ctx, coro):
    st = _state(ctx)
    t = asyncio.create_task(coro)
    st.tasks.add(t)
    t.add_done_callback(st.tasks.discard)
    return t


# ---------------------------------------------------------------- small DB helpers

def _q(ctx, sql: str, args=()):
    conn = ctx.db()
    try:
        return conn.execute(sql, args).fetchall()
    finally:
        conn.close()


def _one(ctx, sql: str, args=()):
    rows = _q(ctx, sql, args)
    return rows[0] if rows else None


def _x(ctx, sql: str, args=()):
    conn = ctx.db()
    try:
        conn.execute(sql, args)
        conn.commit()
    finally:
        conn.close()


def _set_replica(ctx, file_id: str, provider_id: str, status: str) -> None:
    _x(ctx, "UPDATE replicas SET status=?, updated_real=? WHERE file_id=? AND provider_id=?",
       (status, iso_real(), file_id, provider_id))


def _provider(ctx, pid: str):
    return _one(ctx, "SELECT * FROM providers WHERE id=?", (pid,))


def _file(ctx, fid: str):
    return _one(ctx, "SELECT * FROM files WHERE id=?", (fid,))


def _url(p) -> str:
    return p["url"].rstrip("/")


def _scheduled_on_now(ctx, p) -> bool:
    """Scheduled on and not near a window edge (no flapping at the edges)."""
    pl = _placement(ctx)
    sched = ctx.schedule_of(p)
    now = ctx.clock.now()
    minutes = int(ctx.config["liveness"]["boundary_grace_sim_min"])
    return bool(pl.is_online(sched, now)) and not pl.near_boundary(sched, now, minutes)


def _holder_coverage(ctx, file_id: str) -> tuple[dict, list[str]]:
    rows = _q(ctx, "SELECT p.* FROM replicas r JOIN providers p ON p.id=r.provider_id "
                   "WHERE r.file_id=? AND r.status IN ('pending','stored','suspect')", (file_id,))
    cov = _placement(ctx).coverage([ctx.schedule_of(p) for p in rows])
    return {k: cov[k] for k in ("c1", "c2", "expected", "gaps")}, [p["id"] for p in rows]


# ---------------------------------------------------------------- delivery

async def _source_bytes(ctx, f, avoid: str | None = None) -> tuple[bytes, str] | None:
    path = ctx.staging_dir / f"{f['id']}.bz1"
    if path.exists():
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() == f["sha256"]:
            return data, "staging"
    return await fetch_replica(ctx, f["id"], avoid=avoid)


async def _put(ctx, f, p, data: bytes) -> tuple[bool, str]:
    headers = {"X-Provider-Token": p["token"], "X-SHA256": f["sha256"], "X-Merkle-Root": f["merkle_root"],
               "Content-Type": "application/octet-stream"}
    if "read_hash" in f.keys() and f["read_hash"]:  # owner can fetch directly if the coordinator is down
        headers["X-Read-Hash"] = f["read_hash"]
    try:
        r = await ctx.http.put(f"{_url(p)}/replicas/{f['id']}", content=data, headers=headers, timeout=30.0)
    except Exception as e:
        return False, type(e).__name__
    if 200 <= r.status_code < 300:
        return True, ""
    return False, f"HTTP {r.status_code}"


async def _deliver_one(ctx, file_id: str, provider_id: str, data: bytes | None = None) -> bool:
    st = _state(ctx)
    key = (file_id, provider_id)
    if key in st.inflight:
        return False
    st.inflight.add(key)
    try:
        f, p = _file(ctx, file_id), _provider(ctx, provider_id)
        rep = _one(ctx, "SELECT status FROM replicas WHERE file_id=? AND provider_id=?", key)
        if f is None or p is None or rep is None or rep["status"] != "pending" or f["deleted"]:
            return False
        if ctx.provider_status(p) != "online":
            return False
        if data is None:
            src = await _source_bytes(ctx, f, avoid=provider_id)
            if src is None:
                return False
            data = src[0]
        ok, reason = await _put(ctx, f, p, data)
        if not ok:
            if reason == "HTTP 507":  # host is full: give the copy to someone else
                _set_replica(ctx, file_id, provider_id, "lost")
                ctx.emit("replica.failed", {"file_id": file_id, "provider_id": provider_id, "status": "lost",
                                            "reason": "host has no space"})
            else:
                ctx.emit("replica.pending", {"file_id": file_id, "provider_id": provider_id, "reason": reason})
            return False
        _set_replica(ctx, file_id, provider_id, "stored")
        ctx.emit("replica.stored", {"file_id": file_id, "provider_id": provider_id})
        if key in st.repairs:
            st.repairs.pop(key)
            cov, _ = _holder_coverage(ctx, file_id)
            ctx.emit("repair.done", {"file_id": file_id, "new_provider_id": provider_id, "coverage": cov})
        _after_store(ctx, file_id)
        return True
    finally:
        st.inflight.discard(key)


def _after_store(ctx, file_id: str) -> None:
    """Clean staging and retire bad copies once the file has its full set of stored copies."""
    replicas = int(ctx.config["replicas"])
    good = _one(ctx, "SELECT COUNT(*) AS n FROM replicas WHERE file_id=? AND status='stored'", (file_id,))["n"]
    if good < replicas:
        return
    f = _file(ctx, file_id)
    if f is not None and f["in_staging"]:
        try:
            (ctx.staging_dir / f"{file_id}.bz1").unlink(missing_ok=True)
        except OSError:
            log.warning("couldn't delete staging copy of %s", file_id)
            return
        _x(ctx, "UPDATE files SET in_staging=0 WHERE id=?", (file_id,))
    _x(ctx, "UPDATE replicas SET status='to_remove', updated_real=? WHERE file_id=? AND status IN ('corrupt','lost')",
       (iso_real(), file_id))
    if ctx.config.get("dynamic_placement") and ctx.standby_set():
        # #14: the standby only stands in. Once main hosts hold enough stored copies, its copy is retired.
        rows = _q(ctx, "SELECT p.*, r.status AS rstatus FROM replicas r JOIN providers p ON p.id=r.provider_id "
                       "WHERE r.file_id=?", (file_id,))
        main = sum(1 for r in rows if r["rstatus"] == "stored" and not ctx.is_standby(r))
        if main >= replicas:
            for r in rows:
                if ctx.is_standby(r) and r["rstatus"] in ("pending", "stored", "suspect"):
                    _set_replica(ctx, file_id, r["id"], "to_remove")


async def deliver_now(ctx, file_id: str) -> None:
    """Push pending copies of this file to holders that are on right now (don't wait for offline ones)."""
    f = _file(ctx, file_id)
    if f is None:
        return
    pend = _q(ctx, "SELECT provider_id FROM replicas WHERE file_id=? AND status='pending'", (file_id,))
    if not pend:
        return
    src = await _source_bytes(ctx, f)
    data = src[0] if src else None
    await asyncio.gather(*(_deliver_one(ctx, file_id, r["provider_id"], data) for r in pend),
                         return_exceptions=True)
    _emit_file_status(ctx, file_id)


# ---------------------------------------------------------------- download

async def fetch_replica(ctx, file_id: str, avoid: str | None = None):
    """(bytes, provider_id) from an online stored holder, sha256-checked; None if none."""
    f = _file(ctx, file_id)
    if f is None:
        return None
    rows = _q(ctx, "SELECT p.* FROM replicas r JOIN providers p ON p.id=r.provider_id "
                   "WHERE r.file_id=? AND r.status='stored' AND p.state IN ('vetting','active') "
                   "ORDER BY p.reputation DESC, p.id", (file_id,))
    pl, now = _placement(ctx), ctx.clock.now()
    online = [p for p in rows if ctx.provider_status(p) == "online"]
    # Then holders whose schedule says "on" but whose first heartbeat hasn't arrived yet (shift hand-over).
    waking = [p for p in rows if p not in online and pl.is_online(ctx.schedule_of(p), now)]
    # CONTRACT-CHANGES #12: a standby host serves only when no other holder can (stable: keeps the order above)
    standby = getattr(ctx, "is_standby", None)
    if standby is not None:
        online.sort(key=lambda p: standby(p))
        waking.sort(key=lambda p: standby(p))
    for p in online + waking:
        if p["id"] == avoid:
            continue
        try:
            r = await ctx.http.get(f"{_url(p)}/replicas/{file_id}", headers={"X-Provider-Token": p["token"]},
                                   timeout=30.0)
        except Exception:
            continue
        if r.status_code != 200:
            continue
        if hashlib.sha256(r.content).hexdigest() != f["sha256"]:
            _set_replica(ctx, file_id, p["id"], "corrupt")
            ctx.emit("replica.failed", {"file_id": file_id, "provider_id": p["id"], "status": "corrupt",
                                        "reason": "sha256 mismatch on download"})
            _emit_file_status(ctx, file_id)
            continue
        return r.content, p["id"]
    return None


# ---------------------------------------------------------------- audits

async def _challenge(ctx, f, p, n_leaves: int) -> tuple[bool | None, str, int, list[int]]:
    """Ask the host for random leaves + proofs. ok=True pass, False bad data/missing, None = no answer."""
    count = max(1, int(f["leaf_count"]))
    leaves = sorted(random.sample(range(count), min(n_leaves, count)))
    nonce = secrets.token_hex(8)
    t0 = time.perf_counter()
    try:
        r = await ctx.http.post(f"{_url(p)}/audit", json={"file_id": f["id"], "leaves": leaves, "nonce": nonce},
                                headers={"X-Provider-Token": p["token"]},
                                timeout=float(ctx.config["audit"]["deadline_s"]))
    except Exception as e:
        return None, f"no answer ({type(e).__name__})", int((time.perf_counter() - t0) * 1000), leaves
    latency = int((time.perf_counter() - t0) * 1000)
    if r.status_code == 404:
        return False, "copy missing on host", latency, leaves
    if r.status_code == 503:
        return None, "host says it is offline", latency, leaves
    if r.status_code != 200:
        return None, f"HTTP {r.status_code}", latency, leaves
    try:
        body = r.json()
        if body.get("file_id") != f["id"] or body.get("nonce") != nonce:
            return False, "wrong file or nonce echoed", latency, leaves
        items = body.get("items") or []
        if sorted(int(it["leaf"]) for it in items) != leaves:
            return False, "wrong leaves returned", latency, leaves
        for it in items:
            leaf = base64.b64decode(it["leaf_b64"])
            if not merkle.verify_proof(f["merkle_root"], int(it["leaf"]), leaf, it["proof"]):
                return False, f"bad proof for leaf {it['leaf']}", latency, leaves
    except Exception as e:
        return False, f"malformed answer ({type(e).__name__})", latency, leaves
    return True, "", latency, leaves


def _record(ctx, f, p, ok: bool | None, reason: str, latency: int, leaves: list[int]) -> None:
    """Write the audits row, update counters/reputation, and handle bad proofs + promotion."""
    cfg = ctx.config
    alpha = float(cfg["reputation"]["alpha"])
    x = 1.0 if ok else 0.0
    conn = ctx.db()
    try:
        conn.execute("INSERT INTO audits(file_id, provider_id, leaves, ok, latency_ms, reason, sim_time, real_time) "
                     "VALUES (?,?,?,?,?,?,?,?)",
                     (f["id"], p["id"], json.dumps(leaves), 1 if ok else 0, latency, reason or None,
                      iso_sim(ctx.clock.now()), iso_real()))
        if ok:
            conn.execute("UPDATE providers SET audits_ok=audits_ok+1, reputation=(1-?)*reputation+?*? WHERE id=?",
                         (alpha, alpha, x, p["id"]))
        else:
            conn.execute("UPDATE providers SET audits_fail=audits_fail+1, reputation=(1-?)*reputation+?*? WHERE id=?",
                         (alpha, alpha, x, p["id"]))
        conn.execute("UPDATE replicas SET last_audit_real=? WHERE file_id=? AND provider_id=?",
                     (iso_real(), f["id"], p["id"]))
        conn.commit()
    finally:
        conn.close()
    ctx.emit("audit.result", {"file_id": f["id"], "provider_id": p["id"], "ok": bool(ok), "latency_ms": latency,
                              "leaves": leaves, "reason": reason})

    if ok is False:
        status = "lost" if reason == "copy missing on host" else "corrupt"
        _set_replica(ctx, f["id"], p["id"], status)
        ctx.emit("replica.failed", {"file_id": f["id"], "provider_id": p["id"], "status": status, "reason": reason})
        if status == "corrupt":
            _x(ctx, "UPDATE providers SET bad_proofs=bad_proofs+1 WHERE id=?", (p["id"],))
            ctx.provider_event(p["id"], "bad_proof", reason)
        _emit_file_status(ctx, f["id"])

    q = _provider(ctx, p["id"])
    if q is None:
        return
    if q["state"] in ("vetting", "active") and (
            q["bad_proofs"] >= int(cfg["reputation"]["suspend_after_bad_proofs"])
            or q["reputation"] < float(cfg["reputation"]["suspend_below"])):
        _suspend(ctx, q, f"reputation {q['reputation']:.2f}, bad proofs {q['bad_proofs']}")
    elif (q["state"] == "vetting" and q["audits_ok"] >= int(cfg["vetting"]["audits_to_pass"])
          and q["audits_fail"] == 0):
        _x(ctx, "UPDATE providers SET state='active' WHERE id=?", (q["id"],))
        ctx.provider_event(q["id"], "promoted")


def _suspend(ctx, p, why: str) -> None:
    _x(ctx, "UPDATE providers SET state='suspended' WHERE id=?", (p["id"],))
    rows = _q(ctx, "SELECT file_id FROM replicas WHERE provider_id=? AND status IN ('pending','stored','suspect')",
              (p["id"],))
    for r in rows:  # an untrusted host's copies no longer count; repair re-creates them
        _set_replica(ctx, r["file_id"], p["id"], "lost")
        ctx.emit("replica.failed", {"file_id": r["file_id"], "provider_id": p["id"], "status": "lost",
                                    "reason": "host suspended"})
    ctx.provider_event(p["id"], "suspended", why)


async def _audit(ctx, file_id: str, provider_id: str, n_leaves: int | None = None) -> bool | None:
    st = _state(ctx)
    key = (file_id, provider_id)
    if key in st.audit_inflight:
        return None
    st.audit_inflight.add(key)
    try:
        f, p = _file(ctx, file_id), _provider(ctx, provider_id)
        if f is None or p is None:
            return None
        n = n_leaves or int(ctx.config["audit"]["leaves_per_audit"])
        ok, reason, latency, leaves = await _challenge(ctx, f, p, n)
        if ok is None and not _scheduled_on_now(ctx, p):
            return None  # no answer while off by its own schedule (or at the edge): never a penalty
        _record(ctx, f, p, ok, reason, latency, leaves)
        return ok
    finally:
        st.audit_inflight.discard(key)


async def audit_round(ctx) -> None:
    rows = _q(ctx, "SELECT r.file_id, p.* FROM replicas r JOIN providers p ON p.id=r.provider_id "
                   "JOIN files f ON f.id=r.file_id WHERE r.status='stored' AND f.deleted=0 "
                   "AND p.state IN ('vetting','active')")
    eligible = [r for r in rows if ctx.provider_status(r) == "online" and _scheduled_on_now(ctx, r)]
    random.shuffle(eligible)
    batch = eligible[:int(ctx.config["audit"]["batch"])]
    await asyncio.gather(*(_audit(ctx, r["file_id"], r["id"]) for r in batch), return_exceptions=True)


async def verify_file(ctx, file_id: str) -> dict:
    rows = _q(ctx, "SELECT r.status AS rstatus, p.* FROM replicas r JOIN providers p ON p.id=r.provider_id "
                   "WHERE r.file_id=? AND r.status NOT IN ('to_remove','removed') ORDER BY p.created_at, p.id",
              (file_id,))
    n = 2 * int(ctx.config["audit"]["leaves_per_audit"])

    async def one(p):
        status = ctx.provider_status(p)
        base = {"provider_id": p["id"], "name": p["name"], "latency_ms": None}
        if p["rstatus"] == "pending":
            return {**base, "result": "pending"}
        if p["rstatus"] in ("corrupt", "lost"):
            return {**base, "result": "fail"}
        if status != "online":
            return {**base, "result": status if status in ("offline_expected", "offline_unexpected")
                    else "offline_unexpected"}
        f = _file(ctx, file_id)
        ok, reason, latency, leaves = await _challenge(ctx, f, p, n)
        if ok is None and not _scheduled_on_now(ctx, p):
            return {**base, "result": "offline_expected"}  # just switched off by its schedule: no penalty
        _record(ctx, f, p, ok, reason, latency, leaves)
        return {**base, "result": "pass" if ok else "fail", "latency_ms": latency}

    results = await asyncio.gather(*(one(p) for p in rows))
    return {"file_id": file_id, "checked_sim": iso_sim(ctx.clock.now()), "holders": list(results)}


# ---------------------------------------------------------------- liveness

async def liveness_round(ctx) -> None:
    lost_after = timedelta(hours=float(ctx.config["liveness"]["lost_after_sim_h"]))
    now = ctx.clock.now()
    for p in _q(ctx, "SELECT * FROM providers WHERE state IN ('vetting','active')"):
        status = ctx.provider_status(p)
        if status == "offline_unexpected":
            if not p["unexpected_since_sim"]:
                _x(ctx, "UPDATE providers SET unexpected_since_sim=? WHERE id=?", (iso_sim(now), p["id"]))
                for r in _q(ctx, "SELECT file_id FROM replicas WHERE provider_id=? AND status='stored'", (p["id"],)):
                    _set_replica(ctx, r["file_id"], p["id"], "suspect")
                    ctx.emit("replica.failed", {"file_id": r["file_id"], "provider_id": p["id"], "status": "suspect",
                                                "reason": "no heartbeat while scheduled on"})
                    _emit_file_status(ctx, r["file_id"])
            elif now - parse_iso(p["unexpected_since_sim"]) >= lost_after:
                for r in _q(ctx, "SELECT file_id FROM replicas WHERE provider_id=? AND status='suspect'", (p["id"],)):
                    _set_replica(ctx, r["file_id"], p["id"], "lost")
                    ctx.emit("replica.failed", {"file_id": r["file_id"], "provider_id": p["id"], "status": "lost",
                                                "reason": f"missing for {ctx.config['liveness']['lost_after_sim_h']} "
                                                          "sim hours"})
                    _emit_file_status(ctx, r["file_id"])
        elif status == "online":
            if p["unexpected_since_sim"]:
                _x(ctx, "UPDATE providers SET unexpected_since_sim=NULL WHERE id=?", (p["id"],))
            for r in _q(ctx, "SELECT file_id FROM replicas WHERE provider_id=? AND status='suspect'", (p["id"],)):
                _spawn(ctx, _recheck_suspect(ctx, r["file_id"], p["id"]))
            if ctx.config.get("dynamic_placement"):
                # #14: with one copy, a host that was off for long still has the only copy: check it again
                # (only while the file is short of stored copies, so a replaced copy stays retired)
                for r in _q(ctx, "SELECT r.file_id FROM replicas r JOIN files f ON f.id=r.file_id WHERE "
                                 "r.provider_id=? AND r.status='lost' AND f.deleted=0 AND (SELECT COUNT(*) FROM "
                                 "replicas s WHERE s.file_id=r.file_id AND s.status='stored') < ?",
                            (p["id"], int(ctx.config["replicas"]))):
                    _spawn(ctx, _recheck_suspect(ctx, r["file_id"], p["id"]))
        # offline_expected: never changes anything (the team's core rule)


async def _recheck_suspect(ctx, file_id: str, provider_id: str) -> None:
    ok = await _audit(ctx, file_id, provider_id)
    rep = _one(ctx, "SELECT status FROM replicas WHERE file_id=? AND provider_id=?", (file_id, provider_id))
    if ok and rep is not None and rep["status"] in ("suspect", "lost"):
        _set_replica(ctx, file_id, provider_id, "stored")
        ctx.emit("replica.stored", {"file_id": file_id, "provider_id": provider_id})
        _after_store(ctx, file_id)
        _emit_file_status(ctx, file_id)


# ---------------------------------------------------------------- repair + cleanup

def _candidates_with_keep(ctx, size: int, keep: list[str], exclude: set[str]) -> list[dict]:
    cands = ctx.placement_candidates(size, exclude=exclude | set(keep))
    for pid in keep:
        p = _provider(ctx, pid)
        if p is not None:
            cands.append({"id": p["id"], "state": p["state"], "free_bytes": 0, "schedule": ctx.schedule_of(p),
                          "reputation": float(p["reputation"]), "owner_name": p["owner_name"]})
    return cands


def _plan_new_holders(ctx, f, exclude_extra: set[str] = frozenset()) -> list[str]:
    rows = _q(ctx, "SELECT provider_id, status FROM replicas WHERE file_id=?", (f["id"],))
    keep = [r["provider_id"] for r in rows if r["status"] in GOOD and r["provider_id"] not in exclude_extra]
    exclude = {r["provider_id"] for r in rows} | set(exclude_extra)
    replicas = int(ctx.config["replicas"])
    if len(keep) >= replicas:
        return []
    cands = _candidates_with_keep(ctx, int(f["size_cipher"]), keep, exclude)
    choice = _placement(ctx).choose_holders(cands, int(f["size_cipher"]), replicas, keep=keep,
                                            predicted=ctx.predicted(),
                                            max_vetting=int(ctx.config["vetting"]["max_vetting_holders_per_file"]))
    new = [h for h in choice["holders"] if h not in keep]
    st = _state(ctx)
    if choice.get("warning") and st.gap_warned.get(f["id"]) != choice["warning"]:
        st.gap_warned[f["id"]] = choice["warning"]
        if float(choice.get("c1", 0)) < float(ctx.config["coverage"]["warn_below"]):
            ctx.emit("placement.gap", {"file_id": f["id"], "gaps": choice.get("gaps", [])})
    return new


def _add_pending(ctx, file_id: str, new: list[str], lost_pid: str | None, source: str) -> None:
    st = _state(ctx)
    for pid in new:
        _x(ctx, "INSERT OR REPLACE INTO replicas(file_id, provider_id, status, updated_real) VALUES (?,?,'pending',?)",
           (file_id, pid, iso_real()))
        st.repairs[(file_id, pid)] = lost_pid
        ctx.emit("repair.started", {"file_id": file_id, "lost_provider_id": lost_pid, "new_provider_id": pid,
                                    "source": source})


def _pick_source_label(ctx, f) -> str | None:
    if f["in_staging"] and (ctx.staging_dir / f"{f['id']}.bz1").exists():
        return "staging"
    for p in _q(ctx, "SELECT p.* FROM replicas r JOIN providers p ON p.id=r.provider_id "
                     "WHERE r.file_id=? AND r.status='stored' ORDER BY p.reputation DESC", (f["id"],)):
        return p["id"]
    return None


async def _restage(ctx) -> None:
    """Shift hosts may never be on at the same time (morning 06–14 vs night 22–06), so a copy can't always go
    straight from a good holder to the new one. Keep a temporary staging copy while copies are pending."""
    rows = _q(ctx, "SELECT DISTINCT f.* FROM files f JOIN replicas r ON r.file_id=f.id "
                   "WHERE r.status='pending' AND f.deleted=0 AND (SELECT COUNT(*) FROM replicas s "
                   "WHERE s.file_id=f.id AND s.status='stored') < ?", (int(ctx.config["replicas"]),))
    for f in rows:
        path = ctx.staging_dir / f"{f['id']}.bz1"
        if path.exists():
            continue
        got = await fetch_replica(ctx, f["id"])
        if got is None:
            continue
        tmp = path.with_suffix(".bz1.part")
        tmp.write_bytes(got[0])
        tmp.replace(path)
        _x(ctx, "UPDATE files SET in_staging=1 WHERE id=?", (f["id"],))
        log.info("re-staged %s from %s for a pending copy", f["id"], got[1])


async def repair_round(ctx) -> None:
    replicas = int(ctx.config["replicas"])
    # a. deliver pending copies to holders that are on
    pend = _q(ctx, "SELECT r.file_id, r.provider_id FROM replicas r JOIN files f ON f.id=r.file_id "
                   "WHERE r.status='pending' AND f.deleted=0")
    await asyncio.gather(*(_deliver_one(ctx, r["file_id"], r["provider_id"]) for r in pend), return_exceptions=True)

    # b. repair files missing copies
    for f in _q(ctx, "SELECT f.* FROM files f LEFT JOIN replicas r ON r.file_id=f.id "
                     "AND r.status IN ('pending','stored','suspect') WHERE f.deleted=0 "
                     "GROUP BY f.id HAVING COUNT(r.file_id) < ? ORDER BY f.rowid", (replicas,)):
        source = _pick_source_label(ctx, f)
        if source is None:
            continue  # nothing left to copy from (file lost until a holder comes back)
        new = _plan_new_holders(ctx, f)
        if new:
            bad = _one(ctx, "SELECT provider_id FROM replicas WHERE file_id=? AND status IN ('corrupt','lost') "
                            "ORDER BY updated_real DESC", (f["id"],))
            _add_pending(ctx, f["id"], new, bad["provider_id"] if bad else None, source)

    # b2. #14: copies parked on a standby host move to a main host that is on now
    if ctx.config.get("dynamic_placement") and ctx.standby_set():
        sb_ids = [p["id"] for p in _q(ctx, "SELECT id, name FROM providers") if ctx.is_standby(p)]
        for f in _q(ctx, "SELECT * FROM files WHERE deleted=0 AND id IN (SELECT file_id FROM replicas WHERE "
                         f"status='stored' AND provider_id IN ({','.join('?' * len(sb_ids))}))", sb_ids):
            rows = _q(ctx, "SELECT p.*, r.status AS rstatus FROM replicas r JOIN providers p ON p.id=r.provider_id "
                           "WHERE r.file_id=?", (f["id"],))
            sb = {r["id"] for r in rows if ctx.is_standby(r)}
            if not any(r["id"] in sb and r["rstatus"] == "stored" for r in rows):
                continue
            main = [r for r in rows if r["id"] not in sb and r["rstatus"] in ("pending", "stored", "suspect")]
            if len(main) >= replicas:
                continue
            new = _plan_new_holders(ctx, f, exclude_extra=sb)
            new = [pid for pid in new if pid not in sb and (q := _provider(ctx, pid)) is not None
                   and ctx.provider_status(q) == "online"]  # only to a main host that is on now
            if new:
                _add_pending(ctx, f["id"], new, None, "standby")

    # keep a staging copy for every file that still has pending copies (shift hosts never overlap)
    await _restage(ctx)

    # c. clean staging when the file is fully stored
    for f in _q(ctx, "SELECT id FROM files WHERE deleted=0 AND in_staging=1"):
        _after_store(ctx, f["id"])

    # d. remove copies of deleted files and retired copies
    for f in _q(ctx, "SELECT id, in_staging FROM files WHERE deleted=1 AND in_staging=1"):
        (ctx.staging_dir / f"{f['id']}.bz1").unlink(missing_ok=True)
        _x(ctx, "UPDATE files SET in_staging=0 WHERE id=?", (f["id"],))
    _x(ctx, "UPDATE replicas SET status='to_remove', updated_real=? WHERE status NOT IN ('to_remove','removed') "
            "AND file_id IN (SELECT id FROM files WHERE deleted=1)", (iso_real(),))
    removals = _q(ctx, "SELECT r.file_id, p.* FROM replicas r JOIN providers p ON p.id=r.provider_id "
                       "WHERE r.status='to_remove'")
    await asyncio.gather(*(_remove_copy(ctx, r["file_id"], r) for r in removals), return_exceptions=True)

    # e. file.status on change
    on = {p["id"] for p in _q(ctx, "SELECT * FROM providers") if ctx.provider_status(p) == "online"}
    counts: dict[str, list[int]] = {}
    for r in _q(ctx, "SELECT file_id, provider_id FROM replicas WHERE status='stored'"):
        c = counts.setdefault(r["file_id"], [0, 0])
        c[0] += 1
        c[1] += r["provider_id"] in on
    for f in _q(ctx, "SELECT id, in_staging FROM files WHERE deleted=0"):
        _note_file_status(ctx, f, *counts.get(f["id"], (0, 0)))


async def _remove_copy(ctx, file_id: str, p) -> None:
    if p["state"] == "exited":
        _set_replica(ctx, file_id, p["id"], "removed")
        return
    if ctx.provider_status(p) != "online":
        return
    try:
        r = await ctx.http.delete(f"{_url(p)}/replicas/{file_id}", headers={"X-Provider-Token": p["token"]},
                                  timeout=10.0)
    except Exception:
        return
    if r.status_code in (200, 204, 404):
        _set_replica(ctx, file_id, p["id"], "removed")


def _emit_file_status(ctx, file_id: str) -> None:
    f = _file(ctx, file_id)
    if f is None or f["deleted"]:
        return
    rows = _q(ctx, "SELECT r.status AS rstatus, p.* FROM replicas r JOIN providers p ON p.id=r.provider_id "
                   "WHERE r.file_id=?", (file_id,))
    good = sum(1 for r in rows if r["rstatus"] == "stored")
    online = sum(1 for r in rows if r["rstatus"] == "stored" and ctx.provider_status(r) == "online")
    _note_file_status(ctx, f, good, online)


def _note_file_status(ctx, f, good: int, online: int) -> None:
    file_id = f["id"]
    replicas = int(ctx.config["replicas"])
    if good >= replicas:
        status = "stored"
    elif f["in_staging"]:
        status = "staging"
    else:
        status = "degraded" if good > 0 else "lost"
    key = (status, good, online)
    st = _state(ctx)
    if st.file_status.get(file_id) != key:
        st.file_status[file_id] = key
        ctx.emit("file.status", {"file_id": file_id, "status": status, "good_copies": good,
                                 "online_copies_now": online})


# ---------------------------------------------------------------- graceful exit

async def request_exit(ctx, provider_id: str, timeout_s: float = 120.0) -> None:
    """Re-home every copy on this host (copying from it while it's still on), then drop its copies."""
    deadline = time.monotonic() + timeout_s
    rows = _q(ctx, "SELECT r.file_id FROM replicas r JOIN files f ON f.id=r.file_id WHERE r.provider_id=? "
                   "AND r.status IN ('pending','stored','suspect') AND f.deleted=0", (provider_id,))
    exiting = _provider(ctx, provider_id)
    targets: list[tuple[str, list[str]]] = []
    for r in rows:
        f = _file(ctx, r["file_id"])
        new = _plan_new_holders(ctx, f, exclude_extra={provider_id})
        _add_pending(ctx, f["id"], new, provider_id, provider_id)
        targets.append((f["id"], new))

    while time.monotonic() < deadline:
        remaining = 0
        for file_id, new in targets:
            f = _file(ctx, file_id)
            data = None
            for pid in new:
                rep = _one(ctx, "SELECT status FROM replicas WHERE file_id=? AND provider_id=?", (file_id, pid))
                if rep is None or rep["status"] != "pending":
                    continue
                if data is None:
                    data = await _bytes_from(ctx, f, exiting) or (await _source_bytes(ctx, f) or (None,))[0]
                if not await _deliver_one(ctx, file_id, pid, data):
                    remaining += 1
        if remaining == 0:
            break
        await asyncio.sleep(1.0)

    for file_id, _ in targets:
        _set_replica(ctx, file_id, provider_id, "to_remove")
        await _remove_copy(ctx, file_id, exiting)
        _emit_file_status(ctx, file_id)


async def _bytes_from(ctx, f, p) -> bytes | None:
    if p is None:
        return None
    try:
        r = await ctx.http.get(f"{_url(p)}/replicas/{f['id']}", headers={"X-Provider-Token": p["token"]},
                               timeout=30.0)
    except Exception:
        return None
    if r.status_code == 200 and hashlib.sha256(r.content).hexdigest() == f["sha256"]:
        return r.content
    return None


# ---------------------------------------------------------------- receipts

def make_receipt(ctx, file_id: str):
    cov, holders = _holder_coverage(ctx, file_id)
    return receipts.make_receipt(ctx, file_id, cov["c1"], holders)


def receipt_public_jwk(ctx) -> dict:
    return receipts.receipt_public_jwk(ctx)


# ---------------------------------------------------------------- background

async def _forever(ctx, name: str, fn, interval: float) -> None:
    while True:
        try:
            await fn(ctx)
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("%s round failed; continuing", name)
        await asyncio.sleep(interval)


async def run_background(ctx) -> None:
    cfg = ctx.config
    await asyncio.gather(
        _forever(ctx, "audit", audit_round, float(cfg["audit"]["interval_s"])),
        _forever(ctx, "liveness", liveness_round, 1.0),
        _forever(ctx, "repair", repair_round, float(cfg["repair"]["interval_s"])),
    )
