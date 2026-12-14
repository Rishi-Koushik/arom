"""Module 07: ledger, billing and host earnings in demo credits (paise). CONTRACT §11.4, §15. Stdlib only.

Users pay per GB-month in cumulative tiers; hosts earn per GB-hour of VERIFIED copies. Hours a host is
off by its own schedule still earn; hours it promised to be on but wasn't earn nothing.
"""
from __future__ import annotations

import logging
from datetime import datetime

from shared.clock import iso_sim, parse_iso
from shared.privacy import mask_name

__all__ = ["tiered_monthly_paise", "on_sim_hour", "on_provider_event", "summary", "quote"]

log = logging.getLogger("ledger")
HOURS_PER_MONTH = 720


# ---------------------------------------------------------------- pricing maths

def tiered_monthly_paise(gb: float, tiers: list[dict]) -> tuple[float, list[dict]]:
    """Cumulative bands, like income tax. 1200 GB → 100×30 + 900×25 + 200×20 = 29,500 paise."""
    total, lower, breakdown = 0.0, 0.0, []
    for t in tiers:
        upper = t.get("up_to_gb")
        if gb <= lower:
            break
        band_gb = (min(gb, upper) if upper is not None else gb) - lower
        if band_gb > 0:
            paise = band_gb * float(t["paise_per_gb_month"])
            total += paise
            band = f"{lower:g}–{upper:g} GB" if upper is not None else f"above {lower:g} GB"
            breakdown.append({"band": band, "gb": round(band_gb, 6), "paise": round(paise, 4)})
        if upper is None:
            break
        lower = float(upper)
    return total, breakdown


def _scale(cfg: dict) -> int:
    return int(cfg["pricing"].get("demo_billing_scale", 1)) if cfg.get("demo_mode") else 1


def _gb(nbytes: int, cfg: dict) -> float:
    return nbytes / 1e9 * _scale(cfg)


# ---------------------------------------------------------------- DB helpers

def _ensure_meta(conn) -> None:
    conn.execute("CREATE TABLE IF NOT EXISTS ledger_meta(key TEXT PRIMARY KEY, value TEXT)")


def _user_bytes(conn, replicas: int) -> dict[str, int]:
    """Σ size_cipher of each user's non-deleted files whose derived status ≠ lost."""
    rows = conn.execute(
        "SELECT f.owner_id, f.size_cipher, f.in_staging, "
        "(SELECT COUNT(*) FROM replicas r WHERE r.file_id=f.id AND r.status='stored') AS good "
        "FROM files f WHERE f.deleted=0").fetchall()
    out: dict[str, int] = {}
    for r in rows:
        lost = r["good"] == 0 and not r["in_staging"]
        if not lost:
            out[r["owner_id"]] = out.get(r["owner_id"], 0) + int(r["size_cipher"])
    return out


def _provider_bytes(conn, pid: str) -> int:
    return int(conn.execute("SELECT COALESCE(SUM(f.size_cipher),0) FROM replicas r JOIN files f ON f.id=r.file_id "
                            "WHERE r.provider_id=? AND r.status='stored'", (pid,)).fetchone()[0])


def _held(conn, pid: str) -> float:
    row = conn.execute("SELECT "
                       "COALESCE(SUM(CASE WHEN kind='hold' THEN amount_paise END),0) - "
                       "COALESCE(SUM(CASE WHEN kind IN ('release','forfeit') THEN amount_paise END),0) "
                       "FROM ledger WHERE party='provider' AND party_id=?", (pid,)).fetchone()
    return max(0.0, float(row[0]))


def _insert(conn, sim_time: str, party: str, party_id: str, kind: str, amount: float, memo: str) -> None:
    conn.execute("INSERT INTO ledger(sim_time, party, party_id, kind, amount_paise, memo) VALUES (?,?,?,?,?,?)",
                 (sim_time, party, party_id, kind, amount, memo))


# ---------------------------------------------------------------- hourly accrual

def on_sim_hour(ctx, hour_start: datetime) -> None:
    """Accrue one sim hour of charges and earnings. Calling twice for the same hour adds nothing."""
    cfg = ctx.config
    hour_iso = iso_sim(hour_start)
    emits: list[dict] = []
    conn = ctx.db()
    try:
        _ensure_meta(conn)
        conn.commit()
        row = conn.execute("SELECT value FROM ledger_meta WHERE key='last_hour'").fetchone()
        if row and parse_iso(row["value"]) >= hour_start:
            return
        conn.execute("BEGIN IMMEDIATE")
        pricing = cfg["pricing"]

        # Users: tiered monthly price / 720 per hour
        names = {r["id"]: r["name"] for r in conn.execute("SELECT id, name FROM users")}
        for uid, nbytes in _user_bytes(conn, int(cfg["replicas"])).items():
            monthly, _ = tiered_monthly_paise(_gb(nbytes, cfg), pricing["tiers"])
            charge = monthly / HOURS_PER_MONTH
            if charge > 0:
                memo = f"{nbytes / 1e6:.2f} MB stored" + (f" (demo scale ×{_scale(cfg)})" if _scale(cfg) > 1 else "")
                _insert(conn, hour_iso, "user", uid, "charge", charge, memo)
                emits.append({"party": "user", "party_id": uid, "kind": "charge", "amount_paise": charge,
                              "memo": f"{mask_name(names[uid]) if uid in names else uid}: {memo}"})  # #8: /api/events is public

        # Hosts: pay for verified copies, only while online or off by their own schedule
        payout = float(pricing["payout_paise_per_gb_month"])
        hold_pct = float(pricing["hold_pct_while_vetting"]) / 100.0
        for p in conn.execute("SELECT * FROM providers WHERE state IN ('vetting','active')").fetchall():
            nbytes = _provider_bytes(conn, p["id"])
            if nbytes <= 0:
                continue
            status = ctx.provider_status(p)
            if status not in ("online", "offline_expected"):
                continue  # promised to be on but wasn't: no pay this hour
            amount = _gb(nbytes, cfg) * payout / HOURS_PER_MONTH
            if amount <= 0:
                continue
            if p["state"] == "vetting":
                hold = amount * hold_pct
                earn = amount - hold
                _insert(conn, hour_iso, "provider", p["id"], "hold", hold, "held while vetting")
            else:
                hold, earn = 0.0, amount
            _insert(conn, hour_iso, "provider", p["id"], "earn", earn, f"{nbytes / 1e6:.2f} MB kept ({status})")
            emits.append({"party": "provider", "party_id": p["id"], "kind": "earn", "amount_paise": earn + hold,
                          "memo": f"{p['name']}: {nbytes / 1e6:.2f} MB kept ({status})"
                                  + (f", {hold:.4f} held" if hold else "")})

        conn.execute("INSERT OR REPLACE INTO ledger_meta(key, value) VALUES ('last_hour', ?)", (hour_iso,))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    for e in emits:
        ctx.emit("ledger.entry", e)


# ---------------------------------------------------------------- events from integrity

def on_provider_event(ctx, provider_id: str, kind: str) -> None:
    if kind not in ("graceful_exit", "suspended", "tamper", "bad_proof"):
        return  # promoted: nothing to do (future pay just isn't held)
    conn = ctx.db()
    try:
        held = _held(conn, provider_id)
        if held <= 0:
            return
        out_kind = "release" if kind == "graceful_exit" else "forfeit"
        sim = iso_sim(ctx.clock.now())
        _insert(conn, sim, "provider", provider_id, out_kind, held, kind)
        conn.commit()
    finally:
        conn.close()
    ctx.emit("ledger.entry", {"party": "provider", "party_id": provider_id, "kind": out_kind,
                              "amount_paise": held, "memo": kind})


# ---------------------------------------------------------------- read side

def summary(ctx) -> dict:
    cfg = ctx.config
    conn = ctx.db()
    try:
        sums: dict[tuple[str, str], dict[str, float]] = {}
        for r in conn.execute("SELECT party, party_id, kind, SUM(amount_paise) AS s FROM ledger "
                              "GROUP BY party, party_id, kind"):
            sums.setdefault((r["party"], r["party_id"]), {})[r["kind"]] = float(r["s"])
        stored = _user_bytes(conn, int(cfg["replicas"]))
        users = []
        for u in conn.execute("SELECT id, name FROM users ORDER BY created_at, id"):
            nbytes = stored.get(u["id"], 0)
            billed = sums.get(("user", u["id"]), {}).get("charge", 0.0)
            if nbytes == 0 and billed == 0:
                continue
            monthly, _ = tiered_monthly_paise(_gb(nbytes, cfg), cfg["pricing"]["tiers"])
            users.append({"user_id": u["id"], "name": u["name"], "stored_bytes": nbytes,
                          "billed_paise": round(billed, 4), "monthly_estimate_paise": round(monthly, 2)})
        providers = []
        for p in conn.execute("SELECT id, name FROM providers ORDER BY created_at, id"):
            s = sums.get(("provider", p["id"]), {})
            providers.append({"provider_id": p["id"], "name": p["name"],
                              "earned_paise": round(s.get("earn", 0.0) + s.get("release", 0.0), 4),
                              "held_paise": round(max(0.0, s.get("hold", 0.0) - s.get("release", 0.0)
                                                      - s.get("forfeit", 0.0)), 4),
                              "forfeited_paise": round(s.get("forfeit", 0.0), 4)})
        billed = sum(v.get("charge", 0.0) for (party, _), v in sums.items() if party == "user")
        paid = sum(v.get("earn", 0.0) + v.get("release", 0.0) for (party, _), v in sums.items() if party == "provider")
        return {"demo_scale": _scale(cfg), "users": users, "providers": providers,
                "platform": {"billed_paise": round(billed, 4), "paid_paise": round(paid, 4),
                             "margin_paise": round(billed - paid, 4)}}
    finally:
        conn.close()


def quote(gb: float, config: dict) -> dict:
    p, c = config["pricing"], config["compare"]
    ours, breakdown = tiered_monthly_paise(gb, p["tiers"])
    google, plan = None, "no single plan"
    for g in sorted(c["google_one_monthly_paise"], key=lambda x: x["gb"]):
        if g["gb"] >= gb:
            google, plan = int(g["paise"]), f"{g['gb']} GB plan"
            break
    b2 = gb / 1000 * float(c["b2_usd_per_tb_month"]) * float(c["inr_per_usd"]) * 100
    cost = gb * (int(config["replicas"]) * float(p["payout_paise_per_gb_month"])
                 + float(p["platform_overhead_paise_per_gb_month"]))
    return {"gb": gb, "ours_paise": round(ours), "breakdown": breakdown, "google_one_paise": google,
            "google_plan": plan, "b2_paise": round(b2), "cost_to_us_paise": round(cost),
            "margin_paise": round(ours) - round(cost)}
