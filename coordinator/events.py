"""Event bus + Server-Sent Events (CONTRACT §10, plus the `id:` line from CONTRACT-CHANGES #2)."""
from __future__ import annotations

import asyncio
import json
import logging
import threading
from typing import AsyncIterator, Callable

log = logging.getLogger("coordinator.events")

REPLAY_LAST = 50          # events replayed on a fresh connect
REPLAY_RESUME_MAX = 500   # cap when resuming from Last-Event-ID
PING_EVERY_S = 15.0
QUEUE_MAX = 1000


def format_sse(ev: dict) -> str:
    payload = {"type": ev["type"], "sim_time": ev["sim_time"], "real_time": ev["real_time"], "data": ev["data"]}
    return f"id: {ev['id']}\nevent: {ev['type']}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"


def row_to_event(row) -> dict:
    try:
        data = json.loads(row["data_json"]) if row["data_json"] else {}
    except ValueError:
        data = {}
    return {"id": row["id"], "type": row["type"], "sim_time": row["sim_time"], "real_time": row["real_time"],
            "data": data}


class EventBus:
    """Stores every event in the `events` table and pushes it to live SSE subscribers.

    `publish` is safe from any thread or task, never blocks on subscribers and never raises.
    """

    def __init__(self, db: Callable, sim_now: Callable[[], str], real_now: Callable[[], str]):
        self._db = db
        self._sim_now = sim_now
        self._real_now = real_now
        self._subs: set[tuple[asyncio.AbstractEventLoop, asyncio.Queue]] = set()
        self._lock = threading.Lock()

    def publish(self, type_: str, data: dict) -> int | None:
        try:
            sim, real = self._sim_now(), self._real_now()
            data_json = json.dumps(data, ensure_ascii=False, default=str)
            conn = self._db()
            try:
                cur = conn.execute("INSERT INTO events(type, sim_time, real_time, data_json) VALUES (?,?,?,?)",
                                   (type_, sim, real, data_json))
                conn.commit()
                ev_id = cur.lastrowid
            finally:
                conn.close()
            ev = {"id": ev_id, "type": type_, "sim_time": sim, "real_time": real, "data": json.loads(data_json)}
            with self._lock:
                subs = list(self._subs)
            for loop, q in subs:
                try:
                    loop.call_soon_threadsafe(_put_nowait, q, ev)
                except RuntimeError:  # loop closed
                    with self._lock:
                        self._subs.discard((loop, q))
            return ev_id
        except Exception:  # emit must never raise
            log.exception("emit failed for %s", type_)
            return None

    def subscribe(self) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=QUEUE_MAX)
        with self._lock:
            self._subs.add((asyncio.get_running_loop(), q))
        return q

    def unsubscribe(self, q: asyncio.Queue) -> None:
        with self._lock:
            self._subs = {s for s in self._subs if s[1] is not q}

    def replay(self, after_id: int | None) -> list[dict]:
        conn = self._db()
        try:
            if after_id is None:
                rows = conn.execute("SELECT * FROM events ORDER BY id DESC LIMIT ?", (REPLAY_LAST,)).fetchall()
                rows = list(reversed(rows))
            else:
                rows = conn.execute("SELECT * FROM events WHERE id > ? ORDER BY id LIMIT ?",
                                    (after_id, REPLAY_RESUME_MAX)).fetchall()
        finally:
            conn.close()
        return [row_to_event(r) for r in rows]

    async def stream(self, last_event_id: int | None = None,
                     is_disconnected: Callable | None = None,
                     ping_every: float = PING_EVERY_S) -> AsyncIterator[str]:
        """SSE generator: replay (last 50, or everything after Last-Event-ID), then live events."""
        q = self.subscribe()
        try:
            replayed = self.replay(last_event_id)
            seen = replayed[-1]["id"] if replayed else (last_event_id or 0)
            for ev in replayed:
                yield format_sse(ev)
            while True:
                if is_disconnected is not None and await is_disconnected():
                    break
                try:
                    ev = await asyncio.wait_for(q.get(), timeout=ping_every)
                except asyncio.TimeoutError:
                    yield ": ping\n\n"
                    continue
                if ev["id"] <= seen:  # already sent during replay
                    continue
                seen = ev["id"]
                yield format_sse(ev)
        finally:
            self.unsubscribe(q)


def _put_nowait(q: asyncio.Queue, ev: dict) -> None:
    try:
        q.put_nowait(ev)
    except asyncio.QueueFull:
        log.warning("SSE subscriber queue full; dropping event %s", ev.get("id"))
