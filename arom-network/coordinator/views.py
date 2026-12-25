"""Builds the CONTRACT §8 response shapes: FileInfo, ProviderInfo and the network snapshot."""
from __future__ import annotations

import json
import logging

from coordinator.db import SHOWN_REPLICA
from coordinator.relay import is_relay
from shared.privacy import mask_name

log = logging.getLogger("coordinator.views")


def file_status(in_staging: int, good: int, replicas: int) -> str:
    if good >= replicas:
        return "stored"
    if in_staging:
        return "staging"
    return "degraded" if good > 0 else "lost"


def _coverage(ctx, holder_rows) -> dict:
    """Coverage of the holders that still count (pending/stored/suspect)."""
    rows = [p for p in holder_rows if p["replica_status"] in ("pending", "stored", "suspect")]
    schedules = [ctx.schedule_of(p) for p in rows]
    probs = None
    pred = ctx.predicted()
    if pred and rows and all(p["id"] in pred for p in rows):
        probs = [pred[p["id"]] for p in rows]
    try:
        cov = ctx.mods.placement.coverage(schedules, probs)
    except Exception:
        log.exception("placement.coverage failed")
        cov = {"c1": 0.0, "c2": 0.0, "expected": 0.0, "gaps": []}
    return {"c1": cov.get("c1", 0.0), "c2": cov.get("c2", 0.0), "expected": cov.get("expected", 0.0),
            "gaps": cov.get("gaps", [])}


def file_info(ctx, conn, f) -> dict:
    return file_infos(ctx, conn, [f])[0]


def file_infos(ctx, conn, files) -> list[dict]:
    """FileInfo for many files: one query for all holders, and each host's status worked out once."""
    now = ctx.clock.now()
    marks = ",".join("?" * len(SHOWN_REPLICA))
    by_file: dict[str, list] = {}
    ids = [f["id"] for f in files]
    for i in range(0, len(ids), 500):
        part = ids[i:i + 500]
        for r in conn.execute(f"SELECT file_id, provider_id, status AS replica_status FROM replicas WHERE file_id IN "
                              f"({','.join('?' * len(part))}) AND status IN ({marks})", (*part, *SHOWN_REPLICA)):
            by_file.setdefault(r["file_id"], []).append(r)
    hosts = {}
    if by_file:
        for n, p in enumerate(conn.execute("SELECT * FROM providers ORDER BY created_at, id").fetchall()):
            hosts[p["id"]] = [n, p, None]
    cov_cache: dict[tuple, dict] = {}
    out = []
    for f in files:
        reps = sorted(by_file.get(f["id"], []), key=lambda r: hosts[r["provider_id"]][0])
        holders, good, online = [], 0, 0
        for r in reps:
            h = hosts[r["provider_id"]]
            p = h[1]
            if h[2] is None:
                h[2] = (ctx.provider_status(p), ctx.scheduled_now(p, now))
            status, sched = h[2]
            if r["replica_status"] == "stored":
                good += 1
                online += status == "online"
            holders.append({
                "provider_id": p["id"], "name": p["name"],
                "device_type": p["device_type"], "url": p["url"],          # CONTRACT-CHANGES #1
                "replica_status": r["replica_status"], "status": status, "scheduled_now": sched,
            })
        key = tuple((r["provider_id"], r["replica_status"]) for r in reps)
        if key not in cov_cache:
            cov_cache[key] = _coverage(ctx, [dict(hosts[pid][1], replica_status=st) for pid, st in key])
        out.append({
            "file_id": f["id"], "enc_name": f["enc_name"], "size_cipher": f["size_cipher"], "sha256": f["sha256"],
            "merkle_root": f["merkle_root"],
            "status": file_status(f["in_staging"], good, int(ctx.config["replicas"])),
            "created_sim": f["created_sim"], "good_copies": good, "online_copies_now": online,
            "holders": holders, "coverage": cov_cache[key],
        })
    return out


def _ledger_providers(ctx) -> dict:
    try:
        return {p["provider_id"]: p for p in ctx.mods.ledger.summary(ctx).get("providers", [])}
    except Exception:
        log.exception("ledger.summary failed")
        return {}


def provider_info(ctx, conn, row, ledger_by_id: dict | None = None) -> dict:
    if ledger_by_id is None:
        ledger_by_id = _ledger_providers(ctx)
    reps = conn.execute("SELECT COUNT(*) FROM replicas WHERE provider_id=? AND status IN ('pending','stored','suspect')",
                        (row["id"],)).fetchone()[0]
    sched = ctx.schedule_of(row)
    money = ledger_by_id.get(row["id"], {})
    return {
        "provider_id": row["id"], "name": row["name"], "owner_name": row["owner_name"],
        "device_type": row["device_type"], "url": row["url"],
        "state": row["state"], "status": ctx.provider_status(row),
        "reputation": round(float(row["reputation"]), 4), "schedule": sched, "schedule_label": sched.get("label"),
        "scheduled_now": ctx.scheduled_now(row), "online_now": ctx.online_now(row),
        "used_bytes": row["used_bytes"], "capacity_bytes": row["capacity_bytes"], "replicas": reps,
        "audits_ok": row["audits_ok"], "audits_fail": row["audits_fail"],
        "earned_paise": money.get("earned_paise", 0), "held_paise": money.get("held_paise", 0),
        # CONTRACT-CHANGES #11/#12 (additive): how the network reaches it, and whether it's a standby host
        "link": "relay" if is_relay(row["url"]) else "direct", "standby": ctx.is_standby(row),
    }


def all_providers(ctx, conn) -> list[dict]:
    ledger_by_id = _ledger_providers(ctx)
    rows = conn.execute("SELECT * FROM providers ORDER BY created_at, id").fetchall()
    return [provider_info(ctx, conn, r, ledger_by_id) for r in rows]


def network(ctx, conn) -> dict:
    providers = all_providers(ctx, conn)
    files = []
    rows = conn.execute("SELECT f.*, u.name AS owner_name FROM files f JOIN users u ON u.id=f.owner_id "
                        "WHERE f.deleted=0 ORDER BY f.created_sim DESC, f.rowid DESC").fetchall()
    for f, info in zip(rows, file_infos(ctx, conn, rows)):
        files.append({"file_id": f["id"], "owner_name": mask_name(f["owner_name"]),   # #8: no login needed here
                      "size_cipher": f["size_cipher"],
                      "status": info["status"], "good_copies": info["good_copies"],
                      "online_copies_now": info["online_copies_now"],
                      "holders": [h["provider_id"] for h in info["holders"]], "c1": info["coverage"]["c1"]})

    audits_ok = conn.execute("SELECT COUNT(*) FROM audits WHERE ok=1").fetchone()[0]
    audits_fail = conn.execute("SELECT COUNT(*) FROM audits WHERE ok=0").fetchone()[0]
    repairs = conn.execute("SELECT COUNT(*) FROM events WHERE type='repair.done'").fetchone()[0]
    bytes_stored = conn.execute(
        "SELECT COALESCE(SUM(f.size_cipher),0) FROM replicas r JOIN files f ON f.id=r.file_id "
        "WHERE r.status='stored'").fetchone()[0]

    earned = billed = saved = 0
    try:
        summary = ctx.mods.ledger.summary(ctx)
        earned = sum(p.get("earned_paise", 0) for p in summary.get("providers", []))
        billed = summary.get("platform", {}).get("billed_paise", 0)
        scale = summary.get("demo_scale", 1) or 1
        for u in summary.get("users", []):
            gb = u.get("stored_bytes", 0) / 1e9 * scale
            if gb <= 0:
                continue
            q = ctx.mods.ledger.quote(gb, ctx.config)
            if q.get("google_one_paise") is not None:
                saved += q["google_one_paise"] - q.get("ours_paise", 0)
    except Exception:
        log.exception("ledger numbers for /api/network failed")

    live = [p for p in providers if p["state"] not in ("exited",)]
    return {
        "clock": ctx.clock.snapshot(),
        "providers": providers,
        "files": files,
        "counters": {
            "devices": len(live),
            "bytes_offered": sum(p["capacity_bytes"] for p in live),
            "bytes_stored": bytes_stored,
            "files": len(files),
            "audits_passed": audits_ok,
            "audits_failed": audits_fail,
            "repairs_done": repairs,
            "earned_paise": earned,
            "billed_paise": billed,
            "saved_vs_google_paise": saved,
        },
    }


def receipt_payload(conn, file_id: str) -> dict | None:
    row = conn.execute("SELECT receipt_json, receipt_sig FROM files WHERE id=?", (file_id,)).fetchone()
    if row is None or not row["receipt_json"]:
        return None
    return {"receipt": json.loads(row["receipt_json"]), "receipt_canonical": row["receipt_json"],
            "receipt_sig": row["receipt_sig"] or ""}
