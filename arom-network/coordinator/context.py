"""CoordinatorContext (CONTRACT §11.1): passed to every module function and background loop."""
from __future__ import annotations

import json
import logging
import os
import pathlib
import sqlite3
import threading
import time
from datetime import datetime, timezone

from coordinator import db as dbmod
from coordinator.events import EventBus
from coordinator.modules import Modules
from coordinator.relay import RelayHub, is_relay
from shared.clock import SimClock, iso_real, iso_sim, parse_iso
from shared.config import data_dir as resolve_data_dir

log = logging.getLogger("coordinator.context")


class CoordinatorContext:
    def __init__(self, config: dict, mods: Modules | None = None, clock: SimClock | None = None):
        self.config = config
        self.data_dir: pathlib.Path = resolve_data_dir(config)
        self.staging_dir: pathlib.Path = self.data_dir / "staging"
        self.db_path: pathlib.Path = self.data_dir / "coordinator.db"
        self.clock: SimClock = clock or SimClock.from_config(config)
        self.mods: Modules = mods or Modules.discover()
        self.http = None  # relay.HostHttp (httpx.AsyncClient + relay hub), set in the app lifespan
        self.relay = RelayHub()  # CONTRACT-CHANGES #11: hosts that connect out to the network
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.staging_dir.mkdir(parents=True, exist_ok=True)
        dbmod.init_db(self.db_path)
        self._pool = dbmod.Pool(self.db_path)
        self.bus = EventBus(self.db, lambda: iso_sim(self.clock.now()), iso_real)
        # Per host: when its current "scheduled on" period started (real monotonic time) and whether it has
        # checked in since. Gives a host grace_s real seconds to send its first heartbeat after its shift starts.
        self._on_period: dict[str, dict] = {}
        self._on_lock = threading.Lock()

    # ------------------------------------------------------------------ database

    def db(self) -> sqlite3.Connection:
        """A connection nobody else is using (WAL, busy_timeout, foreign keys, Row factory). The caller closes it,
        which rolls back anything uncommitted and puts it back in the pool for the next caller."""
        return self._pool.take()

    def close_db(self) -> None:
        """Really closes the idle connections (shutdown). db() still works afterwards, just without reuse."""
        self._pool.close()

    # ------------------------------------------------------------------ events

    def emit(self, type: str, data: dict) -> None:
        """Store + broadcast over SSE. Safe from any task or thread; never blocks or raises."""
        self.bus.publish(type, data)

    # ------------------------------------------------------------------ providers

    @staticmethod
    def schedule_of(row) -> dict:
        try:
            return json.loads(row["schedule_json"])
        except (ValueError, TypeError):
            return {"windows": []}

    def online_now(self, row, now: datetime | None = None) -> bool:
        """Heartbeat within `grace_s` (CONTRACT §7). A host that is OFF by its schedule stops heartbeating on
        purpose, so for it a gap of just over two heartbeats already means "off" (CONTRACT-CHANGES #4)."""
        seen = row["last_seen_real"]
        if not seen:
            return False
        # CONTRACT-CHANGES #11: a relay host is only reachable while it's connected (polling), whatever its heartbeat
        if is_relay(row["url"]) and not self.relay.connected(row["id"]):
            return False
        try:
            age = (datetime.now(timezone.utc) - parse_iso(seen)).total_seconds()
        except ValueError:
            return False
        if age > float(self.config["liveness"]["grace_s"]):
            return False
        quick = 2 * float(self.config["liveness"]["heartbeat_interval_s"]) + 1
        return age <= quick or self.scheduled_now(row, now)

    def scheduled_now(self, row, now: datetime | None = None) -> bool:
        try:
            return bool(self.mods.placement.is_online(self.schedule_of(row), now or self.clock.now()))
        except Exception:
            log.exception("is_online failed for %s", row["id"])
            return True

    def provider_status(self, row) -> str:
        """Derived status (CONTRACT §7)."""
        state = row["state"]
        if state in ("exited", "suspended"):
            return state
        now = self.clock.now()
        sched = self.scheduled_now(row, now)
        with self._on_lock:
            if not sched:
                self._on_period.pop(row["id"], None)
                period = None
            else:
                period = self._on_period.setdefault(row["id"], {"since": time.monotonic(), "seen": False})
        if self.online_now(row, now):
            if period is not None:
                period["seen"] = True
            return "online"
        if not sched:
            return "offline_expected"
        # Shift just started and the host hasn't checked in yet: it has grace_s real seconds (CONTRACT §6).
        if not period["seen"] and time.monotonic() - period["since"] < float(self.config["liveness"]["grace_s"]):
            return "offline_expected"
        try:
            minutes = int(self.config["liveness"]["boundary_grace_sim_min"])
            if self.mods.placement.near_boundary(self.schedule_of(row), now, minutes):
                return "offline_expected"
        except Exception:
            log.exception("near_boundary failed for %s", row["id"])
        return "offline_unexpected"

    # ------------------------------------------------------------------ standby hosts (CONTRACT-CHANGES #12)

    def standby_set(self) -> set[str]:
        """Hosts (ids or names) that only take copies while no other host is on: env BZ_STANDBY_HOSTS
        (comma-separated) plus config "standby_hosts". Empty = no standby hosts (every host is equal)."""
        raw = os.environ.get("BZ_STANDBY_HOSTS", "")
        out = {x.strip() for x in raw.split(",") if x.strip()}
        out |= {str(x).strip() for x in (self.config.get("standby_hosts") or []) if str(x).strip()}
        return out

    def is_standby(self, row, standby: set[str] | None = None) -> bool:
        s = self.standby_set() if standby is None else standby
        return bool(s) and (row["id"] in s or row["name"] in s)

    def provider_event(self, provider_id: str, kind: str, detail: str = "") -> None:
        conn = self.db()
        try:
            row = conn.execute("SELECT state FROM providers WHERE id=?", (provider_id,)).fetchone()
        finally:
            conn.close()
        state = row["state"] if row else None
        reason = f"{kind}: {detail}" if detail else kind
        self.emit("provider.state", {"provider_id": provider_id, "state": state, "reason": reason})
        try:
            self.mods.ledger.on_provider_event(self, provider_id, kind)
        except Exception:
            log.exception("ledger.on_provider_event failed")

    # ------------------------------------------------------------------ AI + placement

    def predicted(self) -> dict | None:
        ai = self.mods.ai
        if ai is None or not self.config.get("ai", {}).get("enabled", False):
            return None
        try:
            return ai.predicted_slots(self)
        except Exception:
            log.exception("ai.predicted_slots failed")
            return None

    def placement_candidates(self, size_bytes: int, exclude: set[str] = frozenset()) -> list[dict]:
        """Providers in state vetting|active with free space ≥ size, as placement candidate dicts (§11.2).
        Standby hosts (#12) are left out while a main host is on and can take or already has the file.

        Free space = capacity − max(reported used_bytes, bytes already assigned to it), so a burst of
        uploads can't overfill a host before its next heartbeat.
        """
        conn = self.db()
        try:
            rows = conn.execute(
                "SELECT p.*, COALESCE((SELECT SUM(f.size_cipher) FROM replicas r JOIN files f ON f.id=r.file_id "
                "  WHERE r.provider_id=p.id AND r.status IN ('pending','stored','suspect')), 0) AS assigned "
                "FROM providers p WHERE p.state IN ('vetting','active') ORDER BY p.created_at, p.id").fetchall()
        finally:
            conn.close()
        standby = self.standby_set()
        out, sb_ids, primary_ok = [], set(), False
        for r in rows:
            free = int(r["capacity_bytes"]) - max(int(r["used_bytes"]), int(r["assigned"]))
            sb = self.is_standby(r, standby)
            # CONTRACT-CHANGES #12: a main (non-standby) host that is on and either has room for this file or
            # already holds it means standby hosts stay out of it
            if (standby and not sb and (r["id"] in exclude or free >= size_bytes)
                    and self.provider_status(r) == "online"):
                primary_ok = True
            if r["id"] in exclude or free < size_bytes:
                continue
            if sb:
                sb_ids.add(r["id"])
            out.append({"id": r["id"], "state": r["state"], "free_bytes": free, "schedule": self.schedule_of(r),
                        "reputation": float(r["reputation"]), "owner_name": r["owner_name"]})
        if primary_ok:
            out = [c for c in out if c["id"] not in sb_ids]
        if self.config.get("dynamic_placement"):
            # CONTRACT-CHANGES #14: only hosts that are on right now; if none is, the old list (copies wait)
            on = {r["id"] for r in rows if self.provider_status(r) == "online"}
            live = [c for c in out if c["id"] in on]
            if live:
                out = live
        return out
