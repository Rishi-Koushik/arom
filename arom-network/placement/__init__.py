"""Module 02: schedule-aware placement (CONTRACT §6, §11.2). Standard library only (runs on phones too).

A week is 672 slots of 15 minutes; slot 0 = Monday 00:00 IST. Schedules become int bitmasks
(bit i = slot i), so coverage maths is just |, & and bit_count().
"""
from __future__ import annotations

import itertools
import json
import re
from datetime import datetime, timedelta, timezone
from functools import lru_cache

__all__ = ["SLOTS_PER_WEEK", "validate_schedule", "schedule_slots", "is_online", "near_boundary",
           "next_change", "next_online", "coverage", "choose_holders"]

SLOTS_PER_WEEK = 672
SLOTS_PER_DAY = 96
IST = timezone(timedelta(hours=5, minutes=30))
DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
FULL = (1 << SLOTS_PER_WEEK) - 1
PREFILTER = 25
_TIME = re.compile(r"^\s*(\d{1,2}):(\d{2})\s*$")


# ---------------------------------------------------------------- validation

def _minutes(value, what: str) -> int:
    m = _TIME.match(str(value)) if isinstance(value, str) else None
    if not m:
        raise ValueError(f"{what} time must look like HH:MM (got {value!r})")
    h, mi = int(m.group(1)), int(m.group(2))
    if mi > 59 or h > 24 or (h == 24 and mi != 0):
        raise ValueError(f"{what} time {value!r} isn't a real time")
    return h * 60 + mi


def _hhmm(total_min: int) -> str:
    return f"{total_min // 60:02d}:{total_min % 60:02d}"


def _days_text(days: list[str]) -> str:
    idx = sorted(DAYS.index(d) for d in days)
    if len(idx) == 7:
        return "Daily"
    if idx == list(range(idx[0], idx[-1] + 1)) and len(idx) > 2:
        return f"{DAYS[idx[0]].title()}–{DAYS[idx[-1]].title()}"
    return ", ".join(DAYS[i].title() for i in idx)


def _window_slots(start: str, end: str) -> int:
    s, e = _minutes(start, "start") // 15, _minutes(end, "end") // 15
    return e - s if e > s else SLOTS_PER_DAY - s + e


def validate_schedule(schedule: dict) -> dict:
    """Normalized copy, or ValueError with a human message."""
    if not isinstance(schedule, dict):
        raise ValueError("the schedule must be an object with a 'windows' list")
    windows = schedule.get("windows")
    if not isinstance(windows, list) or not windows:
        raise ValueError("add at least one time window")
    out = []
    for n, w in enumerate(windows, 1):
        if not isinstance(w, dict):
            raise ValueError(f"window {n} must be an object")
        days = w.get("days")
        if days == ["*"] or days == "*":
            nd = list(DAYS)
        elif isinstance(days, list) and days:
            low = []
            for d in days:
                if not isinstance(d, str) or d.strip().lower()[:3] not in DAYS or len(d.strip()) < 3:
                    raise ValueError(f"window {n}: unknown day {d!r} (use mon, tue, wed, thu, fri, sat, sun)")
                low.append(d.strip().lower()[:3])
            nd = [d for d in DAYS if d in set(low)]
        else:
            raise ValueError(f"window {n}: days must be a list like [\"mon\",\"tue\"] or [\"*\"]")
        start_min = _minutes(w.get("start"), "start")
        end_min = _minutes(w.get("end"), "end")
        if start_min == 24 * 60:
            raise ValueError(f"window {n}: a window can't start at 24:00")
        start_min = start_min // 15 * 15
        end_min = min(24 * 60, -(-end_min // 15) * 15)
        if start_min == end_min:
            raise ValueError(f"window {n}: start and end are the same time")
        out.append({"days": nd, "start": _hhmm(start_min), "end": _hhmm(end_min)})
    out.sort(key=lambda w: (DAYS.index(w["days"][0]), w["start"], w["end"], len(w["days"])))
    norm = {"windows": out}
    if bin(_mask_norm(json.dumps(norm, sort_keys=True))).count("1") < 4:
        raise ValueError("the device must be on for at least 1 hour a week")
    label = schedule.get("label")
    if not isinstance(label, str) or not label.strip():
        label = ", ".join(f"{_days_text(w['days'])} {w['start']}–{w['end']}" for w in out)
    return {"label": label.strip(), "windows": out}


# ---------------------------------------------------------------- slots and bitmasks

@lru_cache(maxsize=4096)
def _mask_norm(key: str) -> int:
    """Bitmask of an already-normalized schedule (cached by its JSON)."""
    mask = 0
    for w in json.loads(key)["windows"]:
        s = _minutes(w["start"], "start") // 15
        e = _minutes(w["end"], "end") // 15
        length = e - s if e > s else SLOTS_PER_DAY - s + e  # e <= s: runs overnight into the next day
        for d in w["days"]:
            first = DAYS.index(d) * SLOTS_PER_DAY + s
            for k in range(length):
                mask |= 1 << ((first + k) % SLOTS_PER_WEEK)
    return mask


@lru_cache(maxsize=4096)
def _mask_raw(key: str) -> int:
    try:
        norm = validate_schedule(json.loads(key))
    except (ValueError, TypeError):
        return 0
    return _mask_norm(json.dumps({"windows": norm["windows"]}, sort_keys=True))


def _mask(schedule) -> int:
    try:
        return _mask_raw(json.dumps(schedule, sort_keys=True))
    except (TypeError, ValueError):
        return 0


def schedule_slots(schedule: dict) -> list[bool]:
    m = _mask(schedule)
    return [bool(m >> i & 1) for i in range(SLOTS_PER_WEEK)]


def _slot_of(dt: datetime) -> int:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=IST)
    dt = dt.astimezone(IST)
    return dt.weekday() * SLOTS_PER_DAY + (dt.hour * 60 + dt.minute) // 15


def _slot_start(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=IST)
    dt = dt.astimezone(IST)
    return dt.replace(minute=dt.minute // 15 * 15, second=0, microsecond=0)


# ---------------------------------------------------------------- time queries

def is_online(schedule: dict, sim_dt: datetime) -> bool:
    return bool(_mask(schedule) >> _slot_of(sim_dt) & 1)


def near_boundary(schedule: dict, sim_dt: datetime, minutes: int = 15) -> bool:
    m = _mask(schedule)
    delta = timedelta(minutes=minutes)
    states = {bool(m >> _slot_of(t) & 1) for t in (sim_dt - delta, sim_dt, sim_dt + delta)}
    return len(states) > 1


def next_change(schedule: dict, sim_dt: datetime) -> datetime | None:
    m = _mask(schedule)
    if m in (0, FULL):
        return None
    cur = _slot_of(sim_dt)
    now = bool(m >> cur & 1)
    base = _slot_start(sim_dt)
    for k in range(1, SLOTS_PER_WEEK + 1):
        if bool(m >> ((cur + k) % SLOTS_PER_WEEK) & 1) != now:
            return base + timedelta(minutes=15 * k)
    return None


def next_online(schedule: dict, sim_dt: datetime) -> datetime | None:
    m = _mask(schedule)
    if m == 0:
        return None
    if is_online(schedule, sim_dt):
        return sim_dt.astimezone(IST) if sim_dt.tzinfo else sim_dt.replace(tzinfo=IST)
    return next_change(schedule, sim_dt)


# ---------------------------------------------------------------- coverage

def _gaps(covered: int) -> list[dict]:
    if covered == FULL:
        return []
    if covered == 0:
        return [{"day": "*", "start": "00:00", "end": "24:00", "hours": 168.0}]
    off = [not (covered >> i & 1) for i in range(SLOTS_PER_WEEK)]
    # Start scanning just after a covered slot so a run crossing Sunday→Monday stays in one piece.
    first_cov = next(i for i in range(SLOTS_PER_WEEK) if not off[i])
    runs, i, n = [], 0, SLOTS_PER_WEEK
    while i < n:
        s = (first_cov + i) % n
        if off[s]:
            length = 0
            while i < n and off[(first_cov + i) % n]:
                length += 1
                i += 1
            runs.append((s, length))
        else:
            i += 1
    runs.sort()
    out = []
    for s, length in runs:
        e = (s + length) % n
        start_min = (s % SLOTS_PER_DAY) * 15
        end_min = (e % SLOTS_PER_DAY) * 15
        end_txt = "24:00" if end_min == 0 else _hhmm(end_min)  # the "hours" field gives the exact length
        out.append({"day": DAYS[s // SLOTS_PER_DAY], "start": _hhmm(start_min), "end": end_txt,
                    "hours": length / 4})
    return out


def coverage(schedules: list[dict], probs: list[list[float]] | None = None) -> dict:
    masks = [_mask(s) for s in schedules]
    any_on = 0
    two_on = 0
    for m in masks:
        two_on |= any_on & m
        any_on |= m
    c1 = any_on.bit_count() / SLOTS_PER_WEEK
    c2 = two_on.bit_count() / SLOTS_PER_WEEK
    if probs is None or not masks:
        expected = c1
    else:
        total = 0.0
        for slot in range(SLOTS_PER_WEEK):
            q = 1.0
            for i, m in enumerate(masks):
                p = probs[i][slot] if i < len(probs) and probs[i] is not None else float(m >> slot & 1)
                q *= 1.0 - max(0.0, min(1.0, float(p)))
            total += 1.0 - q
        expected = total / SLOTS_PER_WEEK
    per_hour = []
    for h in range(168):
        per_hour.append(min(sum(m >> (h * 4 + k) & 1 for m in masks) for k in range(4)))
    return {"c1": c1, "c2": c2, "expected": expected, "gaps": _gaps(any_on), "per_hour": per_hour}


def gap_text(gaps: list[dict]) -> str:
    """'No device is on Mon–Sun 02:00–05:00' style sentence (groups identical times across days)."""
    if not gaps:
        return ""
    if gaps[0]["day"] == "*":
        return "No device is ever on"
    groups: dict[tuple, list[str]] = {}
    for g in gaps:
        groups.setdefault((g["start"], g["end"]), []).append(g["day"])
    parts = []
    for (s, e), days in sorted(groups.items(), key=lambda kv: DAYS.index(kv[1][0])):
        dt = _days_text(days)
        dt = "Mon–Sun" if dt == "Daily" else dt
        parts.append(f"{dt} {s}–{e}")
    return "No device is on " + ", ".join(parts)


# ---------------------------------------------------------------- choosing holders

def _expected_fast(masks: list[int], qs: list[list[float] | None], c1: float) -> float:
    if all(q is None for q in qs):
        return c1
    total = 0.0
    for slot in range(SLOTS_PER_WEEK):
        prod = 1.0
        for m, q in zip(masks, qs):
            prod *= q[slot] if q is not None else (0.0 if m >> slot & 1 else 1.0)
        total += 1.0 - prod
    return total / SLOTS_PER_WEEK


def choose_holders(candidates: list[dict], size_bytes: int, replicas: int = 3,
                   keep: list[str] | None = None, predicted: dict[str, list[float]] | None = None,
                   max_vetting: int = 1) -> dict:
    """Pick holders so that keep + chosen cover the week best (CONTRACT §11.2, placement README).

    `keep` ids are looked up in `candidates` for their schedule/owner/state; a keep id that isn't
    there counts with an empty schedule.
    """
    keep = list(dict.fromkeys(keep or []))
    by_id = {c["id"]: c for c in candidates}
    keep_info = [by_id.get(k, {"id": k, "state": "active", "schedule": {"windows": []}, "reputation": 0.5,
                               "free_bytes": 0, "owner_name": k}) for k in keep]

    eligible = []
    for c in candidates:
        if c["id"] in keep or c.get("state") not in ("vetting", "active"):
            continue
        if int(c.get("free_bytes", 0)) < size_bytes:
            continue
        try:
            validate_schedule(c.get("schedule"))
        except ValueError:
            continue
        eligible.append(c)

    def q_of(c):
        if predicted and c["id"] in predicted and predicted[c["id"]]:
            return [1.0 - max(0.0, min(1.0, float(p))) for p in predicted[c["id"]]]
        return None

    keep_masks = [_mask(c.get("schedule")) for c in keep_info]
    keep_union = 0
    for m in keep_masks:
        keep_union |= m
    need = max(0, replicas - len(keep))
    warning_parts = []

    if need == 0 or not eligible:
        chosen = []
        if need > 0:
            have = len(keep)
            warning_parts.append(f"Only {have} device{'s' if have != 1 else ''} available; "
                                 f"file has {have} cop{'ies' if have != 1 else 'y'}")
    else:
        if len(eligible) < need:
            need = len(eligible)
            have = len(keep) + need
            warning_parts.append(f"Only {have} device{'s' if have != 1 else ''} available; "
                                 f"file has {have} cop{'ies' if have != 1 else 'y'}")
        if len(eligible) > PREFILTER:
            eligible.sort(key=lambda c: (-(_mask(c["schedule"]) & ~keep_union).bit_count(),
                                         -float(c.get("reputation", 0)), c["id"]))
            eligible = eligible[:PREFILTER]
        eligible.sort(key=lambda c: c["id"])
        info = [(c, _mask(c["schedule"]), q_of(c)) for c in eligible]
        keep_qs = [q_of(c) for c in keep_info]
        keep_vetting = sum(1 for c in keep_info if c.get("state") == "vetting")

        best_valid = best_any = None
        for combo in itertools.combinations(info, need):
            masks = keep_masks + [m for _, m, _ in combo]
            any_on = two_on = 0
            for m in masks:
                two_on |= any_on & m
                any_on |= m
            c1 = any_on.bit_count() / SLOTS_PER_WEEK
            c2 = two_on.bit_count() / SLOTS_PER_WEEK
            exp = _expected_fast(masks, keep_qs + [q for _, _, q in combo], c1)
            members = keep_info + [c for c, _, _ in combo]
            owners = len({str(c.get("owner_name", c["id"])) for c in members})
            rep = sum(float(c.get("reputation", 0)) for c in members) / len(members)
            free = sum(int(c.get("free_bytes", 0)) for c in members) / len(members)
            score = (round(exp, 3), round(c1, 6), round(c2, 6), owners, round(rep, 6), free)
            ids = [c["id"] for c, _, _ in combo]
            vetting = keep_vetting + sum(1 for c, _, _ in combo if c.get("state") == "vetting")
            if best_any is None or score > best_any[0]:
                best_any = (score, ids)
            if vetting <= max_vetting and (best_valid is None or score > best_valid[0]):
                best_valid = (score, ids)
        chosen = (best_valid or best_any)[1]  # bootstrap: relax the vetting limit silently

    holders = keep + chosen
    chosen_info = keep_info + [by_id[i] for i in chosen]
    schedules = [c.get("schedule") for c in chosen_info]
    probs = None
    if predicted and any(c["id"] in predicted for c in chosen_info):
        probs = [predicted.get(c["id"]) for c in chosen_info]
    cov = coverage(schedules, probs)
    if cov["c1"] < 1.0:
        warning_parts.append(gap_text(cov["gaps"]))
    warning = "; ".join(p for p in warning_parts if p) or None
    return {"holders": holders, "c1": cov["c1"], "c2": cov["c2"], "expected": cov["expected"],
            "gaps": cov["gaps"], "warning": warning}
