"""Relay hosts (CONTRACT-CHANGES #11): hosts the network can't reach connect OUT to it and fetch their work.

A host on home Wi-Fi, a phone on mobile data or any device behind a router can't accept connections from the
internet, so the network can't PUT/GET/DELETE/audit at its address. Such a host registers (or heartbeats) with
url "relay"; the network stores it as `relay://<provider_id>`. Every call the network makes to a host still goes
through `ctx.http` exactly as before; `HostHttp` sends the ones for a relay:// address to this hub instead:

  network code ─ ctx.http.put("relay://<pid>/replicas/<fid>", ...) ─► hub queue ─► host's long poll picks it up
  host ─ GET body (if any) ─ runs the request against itself ─ POST result ─► hub ─► the awaiting caller

Hosts only ever make outbound HTTPS requests to the network (POST relay/poll, GET relay/<task>/body,
POST relay/<task>/result), authenticated with their provider token. Nothing on the host listens to the outside.

Timing: a connected host is always waiting in a long poll, so a task is picked up at once. A call to a host that
hasn't polled lately fails at once (RelayUnavailable) instead of waiting, so downloads fall through to the next
holder quickly. A copy moving to or from the host (/replicas/...) may take as long as a home connection needs (up
to MAX_TRANSFER_S), but is dropped as soon as the host stops polling. Every other request keeps the caller's own
deadline plus GRACE_S: an audit still has to come back within its deadline, so a host can't fetch the data
from somewhere else while answering. That deadline starts when the host can first see the request (it fetched the
body, which holds an audit's leaves), not when the network queued it: a host runs a few tasks at a time, and a
burst of spot-checks when it comes back online must not fail for time spent waiting in line (14 Dec 2026).
"""
from __future__ import annotations

import asyncio
import json
import time
import uuid
from collections import deque
from dataclasses import dataclass, field

SCHEME = "relay://"
POLL_WAIT_S = 20.0        # how long a poll waits for work before answering "nothing yet"
CONNECTED_S = 45.0        # a host that polled within this long counts as connected
PICKUP_S = 25.0           # a connected host must pick a task up within this long
QUEUE_S = 60.0            # ...and start it within this long of asking (it runs a few at a time, so a burst queues)
READ_PICKUP_S = 6.0       # a download (GET /replicas/...) moves on to the next holder sooner: a host that just went
                          # off can still look connected for a while, and someone is waiting for the file
MAX_TRANSFER_S = 900.0    # a copy moving over a home connection (PUT/GET /replicas/...) may take this long
GRACE_S = 1.5             # other requests (audits!) keep the caller's deadline plus one internet round trip
MAX_BATCH = 16            # tasks handed out per poll
PASS_HEADERS = ("content-type", "x-served-by", "x-read-hash")


class RelayUnavailable(ConnectionError):
    """The host isn't connected to the relay right now (like 'connection refused' for a direct host)."""


class RelayTimeout(TimeoutError):
    """The host didn't pick the task up, or stopped polling before answering."""


def is_relay(url: str | None) -> bool:
    return isinstance(url, str) and url.startswith(SCHEME)


def relay_url(provider_id: str) -> str:
    return f"{SCHEME}{provider_id}"


class RelayResponse:
    """The parts of an httpx.Response the network's code uses."""

    def __init__(self, status_code: int, content: bytes, headers: dict[str, str] | None = None):
        self.status_code = int(status_code)
        self.content = content
        self.headers = {k.lower(): v for k, v in (headers or {}).items()}

    @property
    def text(self) -> str:
        return self.content.decode("utf-8", "replace")

    def json(self):
        return json.loads(self.content or b"null")


@dataclass
class _Task:
    id: str
    pid: str
    method: str
    path: str
    headers: dict
    body: bytes | None
    fut: asyncio.Future
    taken: bool = False
    created: float = field(default_factory=time.monotonic)
    started: float | None = None  # when the host could first see the request (body fetched, or picked up if none)


class RelayHub:
    def __init__(self):
        self._queues: dict[str, deque[_Task]] = {}
        self._tasks: dict[str, _Task] = {}
        self._wake: dict[str, asyncio.Event] = {}
        self._last_poll: dict[str, float] = {}
        self._polling: dict[str, int] = {}

    # ------------------------------------------------------------ state
    def connected(self, pid: str) -> bool:
        if self._polling.get(pid, 0) > 0:
            return True
        last = self._last_poll.get(pid)
        return last is not None and time.monotonic() - last < CONNECTED_S

    def snapshot(self) -> dict:
        return {pid: {"connected": self.connected(pid), "queued": len(q)} for pid, q in self._queues.items()}

    def _event(self, pid: str) -> asyncio.Event:
        ev = self._wake.get(pid)
        if ev is None:
            ev = self._wake[pid] = asyncio.Event()
        return ev

    def _drop(self, t: _Task) -> None:
        self._tasks.pop(t.id, None)
        q = self._queues.get(t.pid)
        if q is not None:
            try:
                q.remove(t)
            except ValueError:
                pass

    # ------------------------------------------------------------ network side
    async def call(self, pid: str, method: str, path: str, headers: dict | None = None, body: bytes | None = None,
                   timeout: float | None = None) -> RelayResponse:
        if not self.connected(pid):
            raise RelayUnavailable(f"host {pid} is not connected to the relay")
        loop = asyncio.get_running_loop()
        t = _Task(uuid.uuid4().hex, pid, method.upper(), path, dict(headers or {}), body, loop.create_future())
        self._tasks[t.id] = t
        self._queues.setdefault(pid, deque()).append(t)
        self._event(pid).set()
        start = time.monotonic()
        transfer = path.startswith("/replicas/")
        span = max(float(timeout or 0), MAX_TRANSFER_S) if transfer else float(timeout or 30.0) + GRACE_S
        try:
            # 1) waiting for the host to take the task and start it. The deadline below only begins once the host
            #    can see the request (an audit's leaves are in its body), so a burst of spot-checks queued behind
            #    each other on the host isn't failed for time the host spent not knowing the challenge.
            read = transfer and method.upper() == "GET"
            pickup_end, start_end = start + (READ_PICKUP_S if read else PICKUP_S), start + PICKUP_S + QUEUE_S
            while t.started is None:
                now = time.monotonic()
                if not t.taken and now >= pickup_end:
                    raise RelayTimeout(f"host {pid} didn't pick up {method} {path}")
                if not t.taken and not self.connected(pid):
                    raise RelayTimeout(f"host {pid} went away before picking up {method} {path}")
                if now >= start_end:
                    raise RelayTimeout(f"host {pid} didn't start {method} {path}")
                try:
                    return await asyncio.wait_for(asyncio.shield(t.fut), timeout=0.25)
                except asyncio.TimeoutError:
                    if t.taken and not self.connected(pid):
                        raise RelayTimeout(f"host {pid} stopped polling before {method} {path}")
            # 2) the host's own deadline, from when it could first see the request
            end = t.started + span
            while True:
                left = end - time.monotonic()
                if left <= 0:
                    raise RelayTimeout(f"host {pid} took too long with {method} {path}")
                try:
                    return await asyncio.wait_for(asyncio.shield(t.fut), timeout=min(left, 5.0))
                except asyncio.TimeoutError:
                    if not self.connected(pid):
                        raise RelayTimeout(f"host {pid} stopped polling during {method} {path}")
        finally:
            self._drop(t)
            if not t.fut.done():
                t.fut.cancel()

    # ------------------------------------------------------------ host side
    async def poll(self, pid: str, wait: float = POLL_WAIT_S, gone=None) -> list[dict]:
        """`gone`: optional async () -> bool, true once the host's connection has closed (it was killed or lost
        its network). Tasks are only handed to a poll whose host is still there to receive them."""
        self._polling[pid] = self._polling.get(pid, 0) + 1
        self._last_poll[pid] = time.monotonic()
        dead = False
        try:
            end = time.monotonic() + max(0.0, min(wait, 60.0))
            while True:
                q = self._queues.get(pid)
                if q and gone is not None and await gone():
                    dead = True
                    return []  # nobody is listening: leave the tasks for the host's next (live) poll
                if q:
                    out = []
                    while q and len(out) < MAX_BATCH:
                        t = q.popleft()
                        if t.fut.done():
                            continue
                        t.taken = True
                        if t.body is None:
                            t.started = time.monotonic()  # nothing more to fetch: the host sees it all now
                        out.append({"id": t.id, "method": t.method, "path": t.path, "headers": t.headers,
                                    "has_body": t.body is not None,
                                    "body_bytes": len(t.body) if t.body is not None else 0})
                    if out:
                        return out
                left = end - time.monotonic()
                if left <= 0:
                    return []
                ev = self._event(pid)
                ev.clear()
                try:
                    await asyncio.wait_for(ev.wait(), timeout=min(left, 2.0) if gone is not None else left)
                except asyncio.TimeoutError:
                    if gone is not None and await gone():
                        dead = True
                        return []
                    if time.monotonic() >= end:
                        return []
        finally:
            self._polling[pid] = max(0, self._polling.get(pid, 1) - 1)
            if dead and self._polling[pid] == 0:
                self._last_poll.pop(pid, None)  # the host went away: calls to it fail at once until it polls again
            elif not dead:
                self._last_poll[pid] = time.monotonic()

    def body(self, pid: str, task_id: str) -> bytes | None:
        t = self._tasks.get(task_id)
        if t is None or t.pid != pid:
            return None
        if t.started is None:
            t.started = time.monotonic()  # the host sees the request (for an audit: which leaves) from now
        return t.body if t.body is not None else b""

    def resolve(self, pid: str, task_id: str, status: int, headers: dict, content: bytes) -> bool:
        t = self._tasks.get(task_id)
        if t is None or t.pid != pid or t.fut.done():
            return False
        t.fut.set_result(RelayResponse(status, content, headers))
        return True


class HostHttp:
    """`ctx.http`: an httpx.AsyncClient for direct hosts, the relay hub for relay:// hosts. Same call shapes
    (get/put/post/delete with content=, json=, headers=, timeout=), so the network's code doesn't change."""

    def __init__(self, client, hub: RelayHub):
        self.client = client
        self.hub = hub

    async def request(self, method: str, url: str, *, content: bytes | None = None, json=None,  # noqa: A002
                      headers: dict | None = None, timeout: float | None = None, **kw):
        if not is_relay(url):
            if timeout is not None:
                kw["timeout"] = timeout
            return await self.client.request(method, url, content=content, json=json, headers=headers, **kw)
        rest = url[len(SCHEME):]
        pid, _, path = rest.partition("/")
        h = dict(headers or {})
        body = content
        if json is not None:
            import json as _json
            body = _json.dumps(json).encode("utf-8")
            h.setdefault("Content-Type", "application/json")
        if isinstance(body, str):
            body = body.encode("utf-8")
        return await self.hub.call(pid, method, "/" + path, h, body, timeout)

    async def get(self, url, **kw):
        return await self.request("GET", url, **kw)

    async def put(self, url, **kw):
        return await self.request("PUT", url, **kw)

    async def post(self, url, **kw):
        return await self.request("POST", url, **kw)

    async def delete(self, url, **kw):
        return await self.request("DELETE", url, **kw)

    async def aclose(self):
        await self.client.aclose()
