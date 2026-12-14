"""Simulated clock (CONTRACT §5). Standard library only. Thread-safe.

IST is a fixed +05:30 offset on purpose: Windows has no tz database, so don't use zoneinfo.
"""
from __future__ import annotations

import threading
import time
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))


def iso_sim(dt: datetime) -> str:
    """Sim time as ISO 8601 with +05:30, whole seconds."""
    return dt.astimezone(IST).replace(microsecond=0).isoformat()


def iso_real(dt: datetime | None = None) -> str:
    """Real time as ISO 8601 UTC with a Z suffix, whole seconds."""
    dt = dt or datetime.now(timezone.utc)
    return dt.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def parse_iso(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


class SimClock:
    def __init__(self, speed: float = 360, start_time: str = "08:00", demo_mode: bool = True):
        self._lock = threading.Lock()
        self._speed = float(speed) if demo_mode else 1.0
        self._paused = False
        if demo_mode:
            hh, mm = (int(x) for x in start_time.split(":"))
            today = datetime.now(IST).date()
            start = datetime(today.year, today.month, today.day, hh, mm, tzinfo=IST)
        else:
            start = datetime.now(IST)
        self._anchor_sim = start
        self._anchor_real = time.monotonic()

    @classmethod
    def from_config(cls, cfg: dict) -> "SimClock":
        c = cfg.get("clock", {})
        return cls(c.get("speed", 360), c.get("start_time", "08:00"), bool(cfg.get("demo_mode", True)))

    def _now_locked(self) -> datetime:
        if self._paused:
            return self._anchor_sim
        elapsed = time.monotonic() - self._anchor_real
        return self._anchor_sim + timedelta(seconds=elapsed * self._speed)

    def _rebase_locked(self, sim: datetime) -> None:
        self._anchor_sim = sim
        self._anchor_real = time.monotonic()

    def now(self) -> datetime:
        with self._lock:
            return self._now_locked()

    @property
    def speed(self) -> float:
        with self._lock:
            return self._speed

    @property
    def paused(self) -> bool:
        with self._lock:
            return self._paused

    def set(self, speed: float | None = None, sim_now: datetime | str | None = None,
            paused: bool | None = None) -> None:
        with self._lock:
            cur = self._now_locked()
            if sim_now is not None:
                cur = parse_iso(sim_now) if isinstance(sim_now, str) else sim_now
                if cur.tzinfo is None:
                    cur = cur.replace(tzinfo=IST)
                cur = cur.astimezone(IST)
            self._rebase_locked(cur)
            if speed is not None:
                if speed <= 0:
                    raise ValueError("speed must be > 0")
                self._speed = float(speed)
            if paused is not None:
                self._paused = bool(paused)

    def advance(self, minutes: float) -> None:
        with self._lock:
            self._rebase_locked(self._now_locked() + timedelta(minutes=minutes))

    def snapshot(self) -> dict:
        with self._lock:
            sim = self._now_locked()
            speed, paused = self._speed, self._paused
        sp = int(speed) if float(speed).is_integer() else speed
        return {"sim_now": iso_sim(sim), "speed": sp, "paused": paused, "real_now": iso_real()}
