"""Stand-ins used when an optional module (02 placement, 03 integrity, 07 ledger, shared.merkle) is missing.

They are deliberately simple (CONTRACT §11.6, coordinator/README.md requirement 5):
- placement: every provider counts as scheduled 24 h; the first `replicas` eligible providers are chosen
- integrity: synchronous PUT to the holders, GET from a stored holder, no background loops, unsigned receipts
- ledger: zero money
- merkle: a local copy of the CONTRACT §12 algorithm
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import re
from types import SimpleNamespace

from shared.clock import iso_real, iso_sim

log = logging.getLogger("coordinator.fallbacks")

# ---------------------------------------------------------------- presets (copy of CONTRACT §6)

DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")

BUILTIN_PRESETS = {
    "always": {"label": "Always on (24 h)", "windows": [{"days": ["*"], "start": "00:00", "end": "24:00"}]},
    "morning": {"label": "Morning shift 06:00–14:00", "windows": [{"days": ["*"], "start": "06:00", "end": "14:00"}]},
    "evening": {"label": "Evening shift 14:00–22:00", "windows": [{"days": ["*"], "start": "14:00", "end": "22:00"}]},
    "night": {"label": "Night shift 22:00–06:00", "windows": [{"days": ["*"], "start": "22:00", "end": "06:00"}]},
    "office": {"label": "Office hours Mon–Fri 09–18",
               "windows": [{"days": ["mon", "tue", "wed", "thu", "fri"], "start": "09:00", "end": "18:00"}]},
    "student": {"label": "Student laptop 17:00–01:00", "windows": [{"days": ["*"], "start": "17:00", "end": "01:00"}]},
    "lab": {"label": "College lab Mon–Sat 08–17",
            "windows": [{"days": ["mon", "tue", "wed", "thu", "fri", "sat"], "start": "08:00", "end": "17:00"}]},
}

# ---------------------------------------------------------------- placement

_TIME = re.compile(r"^(\d{1,2}):(\d{2})$")


def _minutes(s: str) -> int:
    m = _TIME.match(str(s).strip())
    if not m:
        raise ValueError(f"time must be HH:MM, got {s!r}")
    h, mi = int(m.group(1)), int(m.group(2))
    if mi > 59 or h > 24 or (h == 24 and mi != 0):
        raise ValueError(f"invalid time {s!r}")
    return h * 60 + mi


def _hhmm(total: int) -> str:
    return f"{total // 60:02d}:{total % 60:02d}"


def _validate_schedule(schedule: dict) -> dict:
    """Structural check only; module 02 does the full rules."""
    if not isinstance(schedule, dict):
        raise ValueError("schedule must be an object")
    windows = schedule.get("windows")
    if not isinstance(windows, list) or not windows:
        raise ValueError("schedule needs at least one window")
    out = []
    for w in windows:
        if not isinstance(w, dict):
            raise ValueError("each window must be an object")
        days = w.get("days")
        if days == ["*"]:
            nd = ["*"]
        elif isinstance(days, list) and days and all(isinstance(d, str) and d.lower() in DAYS for d in days):
            nd = [d for d in DAYS if d in {x.lower() for x in days}]
        else:
            raise ValueError('days must be drawn from mon…sun, or exactly ["*"]')
        start = _minutes(w.get("start", "")) // 15 * 15
        end = -(-_minutes(w.get("end", "")) // 15) * 15
        if start == end:
            raise ValueError("a window can't start and end at the same time")
        out.append({"days": nd, "start": _hhmm(start), "end": _hhmm(end)})
    label = schedule.get("label") or "Custom hours"
    return {"label": str(label), "windows": out}


def _choose_holders(candidates, size_bytes, replicas=3, keep=None, predicted=None, max_vetting=1):
    keep = list(keep or [])
    chosen = list(keep)
    vetting = sum(1 for c in candidates if c["id"] in keep and c["state"] == "vetting")
    for c in candidates:
        if len(chosen) >= replicas:
            break
        if c["id"] in chosen or c["free_bytes"] < size_bytes:
            continue
        if c["state"] == "vetting" and vetting >= max_vetting:
            continue
        chosen.append(c["id"])
        vetting += c["state"] == "vetting"
    # Bootstrap: if the vetting limit left us short, fill with any remaining candidate.
    for c in candidates:
        if len(chosen) >= replicas:
            break
        if c["id"] not in chosen and c["free_bytes"] >= size_bytes:
            chosen.append(c["id"])
    warning = None if len(chosen) >= replicas else f"only {len(chosen)} of {replicas} hosts available"
    c1 = 1.0 if chosen else 0.0
    return {"holders": chosen, "c1": c1, "c2": 0.0, "expected": c1, "gaps": [], "warning": warning}


def _coverage(schedules, probs=None):
    c1 = 1.0 if schedules else 0.0
    return {"c1": c1, "c2": 0.0, "expected": c1, "gaps": [], "per_hour": [len(schedules) and 1] * 168}


placement = SimpleNamespace(
    IS_FALLBACK=True,
    SLOTS_PER_WEEK=672,
    validate_schedule=_validate_schedule,
    is_online=lambda schedule, sim_dt: True,
    near_boundary=lambda schedule, sim_dt, minutes=15: False,
    next_change=lambda schedule, sim_dt: None,
    next_online=lambda schedule, sim_dt: sim_dt,
    coverage=_coverage,
    choose_holders=_choose_holders,
)

# ---------------------------------------------------------------- merkle (CONTRACT §12)


def _h(b: bytes) -> bytes:
    return hashlib.sha256(b).digest()


def _leaf_hashes(data: bytes, leaf_size: int = 1024) -> list[bytes]:
    if not data:
        raise ValueError("data must be non-empty")
    return [_h(b"\x00" + data[i:i + leaf_size]) for i in range(0, len(data), leaf_size)]


def _root_from_leaf_hashes(leaves: list[bytes]) -> str:
    level = list(leaves)
    while len(level) > 1:
        nxt = [_h(b"\x01" + level[i] + level[i + 1]) for i in range(0, len(level) - 1, 2)]
        if len(level) % 2:
            nxt.append(level[-1])  # odd node promoted, not duplicated
        level = nxt
    return level[0].hex()


def _merkle_root(data: bytes, leaf_size: int = 1024) -> tuple[str, int]:
    leaves = _leaf_hashes(data, leaf_size)
    return _root_from_leaf_hashes(leaves), len(leaves)


def _merkle_proof(leaves: list[bytes], index: int) -> list[list[str]]:
    proof, level, i = [], list(leaves), index
    while len(level) > 1:
        if i % 2 == 1:
            proof.append(["L", level[i - 1].hex()])
        elif i + 1 < len(level):
            proof.append(["R", level[i + 1].hex()])
        nxt = [_h(b"\x01" + level[j] + level[j + 1]) for j in range(0, len(level) - 1, 2)]
        if len(level) % 2:
            nxt.append(level[-1])
        level, i = nxt, i // 2
    return proof


def _verify_proof(root_hex: str, index: int, leaf_bytes: bytes, proof: list[list[str]]) -> bool:
    cur = _h(b"\x00" + leaf_bytes)
    for side, hx in proof:
        sib = bytes.fromhex(hx)
        cur = _h(b"\x01" + sib + cur) if side == "L" else _h(b"\x01" + cur + sib)
    return cur.hex() == root_hex


merkle = SimpleNamespace(
    IS_FALLBACK=True,
    leaf_hashes=_leaf_hashes,
    root_from_leaf_hashes=_root_from_leaf_hashes,
    merkle_root=_merkle_root,
    merkle_proof=_merkle_proof,
    verify_proof=_verify_proof,
)

# ---------------------------------------------------------------- integrity


def _set_replica(ctx, file_id: str, provider_id: str, status: str) -> None:
    conn = ctx.db()
    try:
        conn.execute("UPDATE replicas SET status=?, updated_real=? WHERE file_id=? AND provider_id=?",
                     (status, iso_real(), file_id, provider_id))
        conn.commit()
    finally:
        conn.close()


async def _deliver_now(ctx, file_id: str) -> None:
    conn = ctx.db()
    try:
        f = conn.execute("SELECT * FROM files WHERE id=?", (file_id,)).fetchone()
        reps = conn.execute(
            "SELECT p.id, p.url, p.token FROM replicas r JOIN providers p ON p.id=r.provider_id "
            "WHERE r.file_id=? AND r.status='pending'", (file_id,)).fetchall()
    finally:
        conn.close()
    path = ctx.staging_dir / f"{file_id}.bz1"
    if f is None or not reps or not path.exists():
        return
    body = path.read_bytes()
    headers = {"Content-Type": "application/octet-stream", "X-SHA256": f["sha256"], "X-Merkle-Root": f["merkle_root"]}
    if "read_hash" in f.keys() and f["read_hash"]:
        headers["X-Read-Hash"] = f["read_hash"]

    async def put(p):
        try:
            r = await ctx.http.put(f"{p['url'].rstrip('/')}/replicas/{file_id}", content=body,
                                   headers={**headers, "X-Provider-Token": p["token"]}, timeout=30.0)
            ok = 200 <= r.status_code < 300
            reason = "" if ok else f"HTTP {r.status_code}"
        except Exception as e:  # host off or unreachable
            ok, reason = False, type(e).__name__
        if ok:
            _set_replica(ctx, file_id, p["id"], "stored")
            ctx.emit("replica.stored", {"file_id": file_id, "provider_id": p["id"]})
        else:
            ctx.emit("replica.pending", {"file_id": file_id, "provider_id": p["id"], "reason": reason})

    await asyncio.gather(*(put(p) for p in reps))
    _after_delivery(ctx, file_id)


def _after_delivery(ctx, file_id: str) -> None:
    conn = ctx.db()
    try:
        good = conn.execute("SELECT COUNT(*) FROM replicas WHERE file_id=? AND status='stored'",
                            (file_id,)).fetchone()[0]
        if good >= int(ctx.config["replicas"]):
            conn.execute("UPDATE files SET in_staging=0 WHERE id=?", (file_id,))
            conn.commit()
            try:
                (ctx.staging_dir / f"{file_id}.bz1").unlink(missing_ok=True)
            except OSError:
                log.warning("couldn't delete staging copy of %s", file_id)
    finally:
        conn.close()
    from coordinator import views  # local import avoids a cycle
    conn = ctx.db()
    try:
        row = conn.execute("SELECT * FROM files WHERE id=?", (file_id,)).fetchone()
        if row is not None:
            info = views.file_info(ctx, conn, row)
            ctx.emit("file.status", {"file_id": file_id, "status": info["status"],
                                     "good_copies": info["good_copies"],
                                     "online_copies_now": info["online_copies_now"]})
    finally:
        conn.close()


async def _fetch_replica(ctx, file_id: str):
    conn = ctx.db()
    try:
        f = conn.execute("SELECT sha256 FROM files WHERE id=?", (file_id,)).fetchone()
        reps = conn.execute(
            "SELECT p.* FROM replicas r JOIN providers p ON p.id=r.provider_id "
            "WHERE r.file_id=? AND r.status='stored' ORDER BY p.reputation DESC", (file_id,)).fetchall()
    finally:
        conn.close()
    if f is None:
        return None
    for p in reps:
        if ctx.provider_status(p) != "online":
            continue
        try:
            r = await ctx.http.get(f"{p['url'].rstrip('/')}/replicas/{file_id}",
                                   headers={"X-Provider-Token": p["token"]}, timeout=30.0)
        except Exception:
            continue
        if r.status_code != 200:
            continue
        if hashlib.sha256(r.content).hexdigest() != f["sha256"]:
            _set_replica(ctx, file_id, p["id"], "corrupt")
            ctx.emit("replica.failed", {"file_id": file_id, "provider_id": p["id"], "status": "corrupt",
                                        "reason": "sha256 mismatch on download"})
            continue
        return r.content, p["id"]
    return None


async def _verify_file(ctx, file_id: str) -> dict:
    conn = ctx.db()
    try:
        reps = conn.execute(
            "SELECT p.id, p.name FROM replicas r JOIN providers p ON p.id=r.provider_id "
            "WHERE r.file_id=? AND r.status IN ('pending','stored','suspect')", (file_id,)).fetchall()
    finally:
        conn.close()
    return {"file_id": file_id, "checked_sim": iso_sim(ctx.clock.now()),
            "holders": [{"provider_id": r["id"], "name": r["name"], "result": "pending", "latency_ms": None}
                        for r in reps]}


async def _request_exit(ctx, provider_id: str) -> None:
    log.warning("integrity module missing: copies on %s are not re-homed on exit", provider_id)


def _make_receipt(ctx, file_id: str):
    conn = ctx.db()
    try:
        f = conn.execute("SELECT * FROM files WHERE id=?", (file_id,)).fetchone()
        holders = sorted(r[0] for r in conn.execute(
            "SELECT provider_id FROM replicas WHERE file_id=? AND status IN ('pending','stored','suspect')",
            (file_id,)))
        receipt = {"v": 1, "file_id": f["id"], "owner_id": f["owner_id"], "size_cipher": f["size_cipher"],
                   "sha256": f["sha256"], "merkle_root": f["merkle_root"], "leaf_size": int(ctx.config["leaf_size"]),
                   "leaf_count": f["leaf_count"], "holders": holders, "coverage_bp": 10000 if holders else 0,
                   "issued_sim": iso_sim(ctx.clock.now())}
        canonical = json.dumps(receipt, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        conn.execute("UPDATE files SET receipt_json=?, receipt_sig=? WHERE id=?", (canonical, "", file_id))
        conn.commit()
    finally:
        conn.close()
    return receipt, ""


def _receipt_public_jwk(ctx) -> dict:
    raise NotImplementedError("receipt signing needs the integrity module (03)")


integrity = SimpleNamespace(
    IS_FALLBACK=True,
    run_background=None,  # no background loops without module 03
    deliver_now=_deliver_now,
    verify_file=_verify_file,
    fetch_replica=_fetch_replica,
    request_exit=_request_exit,
    make_receipt=_make_receipt,
    receipt_public_jwk=_receipt_public_jwk,
)

# ---------------------------------------------------------------- ledger


def _summary(ctx) -> dict:
    scale = int(ctx.config["pricing"]["demo_billing_scale"]) if ctx.config.get("demo_mode") else 1
    return {"demo_scale": scale, "users": [], "providers": [],
            "platform": {"billed_paise": 0, "paid_paise": 0, "margin_paise": 0}}


def _quote(gb: float, config: dict) -> dict:
    return {"gb": gb, "ours_paise": 0, "breakdown": [], "google_one_paise": None, "google_plan": None,
            "b2_paise": 0, "cost_to_us_paise": 0, "margin_paise": 0}


ledger = SimpleNamespace(
    IS_FALLBACK=True,
    on_sim_hour=lambda ctx, hour_start: None,
    on_provider_event=lambda ctx, provider_id, kind: None,
    summary=_summary,
    quote=_quote,
)


def is_fallback(mod) -> bool:
    return getattr(mod, "IS_FALLBACK", False)
