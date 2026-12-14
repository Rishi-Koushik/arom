"""Provider (host) agent: stores encrypted copies, answers audits, sends heartbeats, follows its usage hours.

Standard library only (CONTRACT §9; provider README) so it also runs on an Android phone under Termux.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import html
import json
import logging
import os
import random
import re
import socket
import struct
import threading
import time
import urllib.error
import urllib.request
from collections import OrderedDict
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from placement import is_online, next_change
from shared import merkle

IST = timezone(timedelta(hours=5, minutes=30))
HEX32 = re.compile(r"^[0-9a-f]{32}$")
HEX64 = re.compile(r"^[0-9a-f]{64}$")
LEAF = 1024
BZ1_MAGIC = b"BZ1\x00"
CHUNK = 1 << 16

log = logging.getLogger("provider")
SSL_CONTEXT = None  # set by --insecure-tls to accept the coordinator's self-signed certificate


def bz1_container_ok(head: bytes, size: int) -> bool:
    """A host only keeps encrypted BZ1 containers: right magic/version and a length that matches the header.
    Anything else (a raw .exe, a script, plain text) is refused, so a host never holds a runnable plaintext file."""
    if len(head) < 32 or head[:4] != BZ1_MAGIC or head[4] != 1:
        return False
    chunk, plain, count = struct.unpack(">IQI", head[8:24])
    return chunk > 0 and count == max(1, -(-plain // chunk)) and size == 32 + count * 28 + plain


# ---------------------------------------------------------------- coordinator calls (urllib)

def api(base: str, method: str, path: str, body: dict | None = None, token: str | None = None,
        timeout: float = 5.0, headers: dict | None = None) -> tuple[int, dict]:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(base.rstrip("/") + path, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("X-Provider-Token", token)
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=SSL_CONTEXT) as r:
            raw = r.read()
            return r.status, (json.loads(raw) if raw else {})
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read() or b"{}")
        except ValueError:
            return e.code, {}


def raw(base: str, method: str, path: str, data: bytes | None = None, headers: dict | None = None,
        timeout: float = 60.0) -> tuple[int, dict, bytes]:
    """Binary request to the coordinator: (status, headers, body). HTTP errors come back as their status."""
    req = urllib.request.Request(base.rstrip("/") + path, data=data, method=method)
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=SSL_CONTEXT) as r:
            return r.status, {k.lower(): v for k, v in r.headers.items()}, r.read()
    except urllib.error.HTTPError as e:
        return e.code, {k.lower(): v for k, v in (e.headers or {}).items()}, e.read() or b""


# Requests to this agent's own server (relay mode) never go through a proxy.
_LOCAL = urllib.request.build_opener(urllib.request.ProxyHandler({}))
RELAY_HEADERS = ("content-type", "x-served-by", "x-read-hash")
RELAY_WORKERS = 4           # spot-checks, health and the rest
RELAY_COPY_WORKERS = 3      # copies moving in or out (/replicas/...): their own lane, so a slow copy never holds up a spot-check


def ip_towards(base_url: str) -> str | None:
    """The IPv4 address this device uses to reach base_url, or None. A UDP connect only picks the route: no packet
    is sent. IPv4 only, because the agent listens on 0.0.0.0. Works on a LAN with no internet (unlike aiming at a
    public address), which is what a host needs after its Wi-Fi gives it a new IP (CONTRACT-CHANGES #9)."""
    try:
        u = urlsplit(base_url)
        host, port = u.hostname, u.port or (443 if u.scheme == "https" else 80)
        infos = socket.getaddrinfo(host, port, family=socket.AF_INET, type=socket.SOCK_DGRAM) if host else []
    except (OSError, ValueError):
        return None
    for *_, addr in infos:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect(addr)
            return s.getsockname()[0]
        except OSError:
            continue
        finally:
            s.close()
    return None


def auto_host(coordinator: str) -> str | None:
    """--advertise-host auto: the IPv4 address this device uses to reach the coordinator. When the coordinator runs
    on this same device (a loopback address), this device's main network address instead (the route to a public
    address; no packet is sent), so phones on the Wi-Fi can still reach it, as before #9."""
    ip = ip_towards(coordinator)
    if ip is None or not ip.startswith("127."):
        return ip
    return ip_towards("http://8.8.8.8:80") or ip


# ---------------------------------------------------------------- Merkle tree cache (fast audits)

def tree_levels(leaves: list[bytes]) -> list[list[bytes]]:
    levels = [list(leaves)]
    while len(levels[-1]) > 1:
        cur = levels[-1]
        nxt = [hashlib.sha256(b"\x01" + cur[i] + cur[i + 1]).digest() for i in range(0, len(cur) - 1, 2)]
        if len(cur) % 2:
            nxt.append(cur[-1])
        levels.append(nxt)
    return levels


def proof_from_levels(levels: list[list[bytes]], index: int) -> list[list[str]]:
    """Same result as shared.merkle.merkle_proof, but the tree is built once per file."""
    proof, i = [], index
    for level in levels[:-1]:
        if i % 2 == 1:
            proof.append(["L", level[i - 1].hex()])
        elif i + 1 < len(level):
            proof.append(["R", level[i + 1].hex()])
        i //= 2
    return proof


# ---------------------------------------------------------------- the agent

class Agent:
    def __init__(self, data_dir: Path, identity: dict, coordinator: str, port: int,
                 enforce_schedule: bool = True, heartbeat_s: float = 3.0, clock_sync_s: float = 2.0,
                 advertise: str | None = None):
        self.data_dir = Path(data_dir)
        self.replica_dir = self.data_dir / "replicas"
        self.replica_dir.mkdir(parents=True, exist_ok=True)
        self.identity = identity
        self.coordinator = coordinator.rstrip("/")
        self.port = port
        self.enforce = enforce_schedule
        self.heartbeat_s = heartbeat_s
        self.clock_sync_s = clock_sync_s
        # CONTRACT-CHANGES #9: "auto" = find this device's address before each heartbeat; an IP or name = always
        # that one; None = don't send an address (the coordinator keeps the registered one).
        self.advertise = advertise
        self.forced: str | None = None
        # CONTRACT-CHANGES #10: what the coordinator's GET /api/clock last said about demo mode. None = it hasn't
        # said (not reached yet, or an older coordinator); the damaging demo switches stay refused until it says True.
        self.demo_mode: bool | None = None
        self._lock = threading.RLock()
        self._clock = None  # (sim_dt, speed, paused, monotonic_at_fetch)
        self._trees: OrderedDict[str, list[list[bytes]]] = OrderedDict()
        self._stop = threading.Event()
        self._kick = threading.Event()  # set when the device switches on: heartbeat right away
        self._was_on: bool | None = None
        self._coord_ok: bool | None = None
        self.server: ThreadingHTTPServer | None = None
        self.used_bytes = self._scan_used()

    # ------------------------------------------------------------ identity shortcuts
    @property
    def pid(self) -> str:
        return self.identity["provider_id"]

    @property
    def token(self) -> str:
        return self.identity["provider_token"]

    @property
    def capacity(self) -> int:
        return int(self.identity["capacity_bytes"])

    @property
    def schedule(self) -> dict:
        return self.identity["schedule"]

    # ------------------------------------------------------------ clock + on/off
    def sync_clock(self) -> bool:
        try:
            code, body = api(self.coordinator, "GET", "/api/clock", timeout=3.0)
        except Exception as e:
            self._coord_state(False, f"can't reach the coordinator ({type(e).__name__})")
            return False
        if code != 200:
            return False
        sim = datetime.fromisoformat(body["sim_now"])
        with self._lock:
            self._clock = (sim, float(body.get("speed", 1)), bool(body.get("paused", False)), time.monotonic())
            if isinstance(body.get("demo_mode"), bool):
                self.demo_mode = body["demo_mode"]
        self._coord_state(True, "connected to the coordinator")
        return True

    def _coord_state(self, ok: bool, msg: str) -> None:
        if self._coord_ok != ok:
            self._coord_ok = ok
            (log.info if ok else log.warning)(msg)

    def sim_now(self) -> datetime:
        with self._lock:
            c = self._clock
        if c is None:
            return datetime.now(IST)
        sim, speed, paused, at = c
        if paused:
            return sim
        return sim + timedelta(seconds=(time.monotonic() - at) * speed)

    def scheduled_online(self) -> bool:
        return is_online(self.schedule, self.sim_now())

    def is_on(self) -> bool:
        if self.forced == "offline":
            return False
        return (not self.enforce) or self.scheduled_online()

    def why(self) -> str:
        if self.forced == "offline":
            return "switched off (demo)"
        if not self.enforce:
            return "always on (schedule not enforced)"
        return "inside its usage hours" if self.scheduled_online() else "outside its usage hours"

    # ------------------------------------------------------------ storage
    def _paths(self, fid: str) -> tuple[Path, Path]:
        return self.replica_dir / f"{fid}.bz1", self.replica_dir / f"{fid}.leaves"

    def _read_path(self, fid: str) -> Path:
        """sha256 of the owner's read key: lets the owner fetch this copy directly when the coordinator is down."""
        return self.replica_dir / f"{fid}.read"

    def owner_may_read(self, fid: str, read_key_hex: str) -> bool:
        try:
            want = self._read_path(fid).read_text().strip()
            got = hashlib.sha256(bytes.fromhex(read_key_hex)).hexdigest()
        except (OSError, ValueError):
            return False
        return HEX64.match(want) is not None and hmac.compare_digest(want, got)

    def _save_read_hash(self, fid: str, value: str | None) -> None:
        if value and HEX64.match(value.strip().lower()):
            self._read_path(fid).write_text(value.strip().lower())

    def _scan_used(self) -> int:
        return sum(p.stat().st_size for p in self.replica_dir.glob("*.bz1"))

    def replica_ids(self) -> list[str]:
        return sorted(p.stem for p in self.replica_dir.glob("*.bz1"))

    def _leaves(self, fid: str) -> list[bytes]:
        raw = self._paths(fid)[1].read_bytes()
        return [raw[i:i + 32] for i in range(0, len(raw), 32)]

    def _tree(self, fid: str) -> list[list[bytes]]:
        with self._lock:
            if fid in self._trees:
                self._trees.move_to_end(fid)
                return self._trees[fid]
        levels = tree_levels(self._leaves(fid))
        with self._lock:
            self._trees[fid] = levels
            while len(self._trees) > 8:
                self._trees.popitem(last=False)
        return levels

    def _forget(self, fid: str) -> None:
        with self._lock:
            self._trees.pop(fid, None)

    # ------------------------------------------------------------ address (CONTRACT-CHANGES #9)
    def advertised_url(self) -> str | None:
        """Where the coordinator and owners should reach this device now, or None to leave it as registered."""
        if not self.advertise:
            return None
        if self.advertise == "relay":  # CONTRACT-CHANGES #11: the network reaches this device through its relay
            return "relay"
        host = auto_host(self.coordinator) if self.advertise == "auto" else self.advertise
        if not host:
            return None  # no route to the coordinator right now: the heartbeat will fail anyway
        if ":" in host and not host.startswith("["):
            host = f"[{host}]"
        scheme = urlsplit(self.identity.get("url") or "").scheme or "http"
        return f"{scheme}://{host}:{self.port}"

    def _note_url(self, url) -> None:
        """The coordinator confirmed this address: keep provider.json in step with it."""
        if not isinstance(url, str) or not url or url == self.identity.get("url"):
            return
        log.info("this device's address changed to %s (was %s); the network now uses the new one",
                 url, self.identity.get("url"))
        with self._lock:
            self.identity["url"] = url
            try:
                (self.data_dir / "provider.json").write_text(json.dumps(self.identity, indent=2), encoding="utf-8")
            except OSError as e:
                log.warning("couldn't save the new address to provider.json (%s)", type(e).__name__)

    # ------------------------------------------------------------ background threads
    def _heartbeat_loop(self) -> None:
        while not self._stop.is_set():
            if self.is_on():
                try:
                    beat = {"used_bytes": self.used_bytes, "capacity_bytes": self.capacity,
                            "replica_ids": self.replica_ids(), "scheduled_online": self.scheduled_online()}
                    url = self.advertised_url()
                    if url:
                        beat["url"] = url
                    code, body = api(self.coordinator, "POST", f"/api/providers/{self.pid}/heartbeat", beat,
                                     token=self.token, timeout=3.0)
                    if code == 404:
                        self._coord_state(False, "the coordinator doesn't know this device (was its data reset?). "
                                                 "Delete provider.json in the data folder to register again.")
                    elif code == 200:
                        self._coord_state(True, "connected to the coordinator")
                        self._note_url((body or {}).get("url") if isinstance(body, dict) else None)
                    elif code == 400:
                        self._coord_state(False, "the coordinator refused this heartbeat: "
                                          + str(((body or {}).get("error") or {}).get("message") or "HTTP 400"))
                except Exception as e:
                    self._coord_state(False, f"can't reach the coordinator ({type(e).__name__})")
            self._kick.wait(self.heartbeat_s)
            self._kick.clear()

    def _clock_loop(self) -> None:
        while not self._stop.is_set():
            self.sync_clock()
            self._check_switch()
            # Between clock syncs, re-check the schedule often so a switch is noticed quickly.
            for _ in range(max(1, int(self.clock_sync_s / 0.25))):
                if self._stop.wait(0.25):
                    return
                self._check_switch()

    def _check_switch(self) -> None:
        on = self.is_on()
        if on != self._was_on:
            log.info("now %s (%s) at sim %s", "ON" if on else "OFF", self.why(), self.sim_now().strftime("%a %H:%M"))
            self._was_on = on
            if on:
                self._kick.set()

    @property
    def relay(self) -> bool:
        return self.advertise == "relay"

    def start(self, host: str | None = None) -> None:
        self.sync_clock()
        # Relay mode (#11): nothing outside this device talks to the server; the relay loop brings the network's
        # requests in over an outbound connection. Otherwise listen on every interface as before.
        host = host or ("127.0.0.1" if self.relay else "0.0.0.0")
        self.server = ThreadingHTTPServer((host, self.port), make_handler(self))
        self.server.daemon_threads = True
        loops = [self.server.serve_forever, self._heartbeat_loop, self._clock_loop]
        if self.relay:
            loops.append(self._relay_loop)
        for target in loops:
            threading.Thread(target=target, daemon=True).start()
        log.info("%s listening on %s:%d (%s)%s", self.identity.get("name"), host, self.port, self.why(),
                 "; reached through the network's relay" if self.relay else "")

    # ------------------------------------------------------------ relay (CONTRACT-CHANGES #11)
    def _relay_loop(self) -> None:
        """Wait for the network's requests (long poll), run each against this agent's own server, send the answer
        back. Every connection is outbound, so this works from any Wi-Fi, a phone hotspot or mobile data."""
        # Two pools: copies, and everything else. Handing a task to a pool never blocks, so this loop keeps polling
        # (and spot-checks keep arriving) even while every copy worker is busy with a slow transfer.
        from concurrent.futures import ThreadPoolExecutor
        pool = ThreadPoolExecutor(RELAY_WORKERS, thread_name_prefix="relay")
        copy_pool = ThreadPoolExecutor(RELAY_COPY_WORKERS, thread_name_prefix="relay-copy")
        backoff = 1.0
        while not self._stop.is_set():
            try:
                code, _, body = raw(self.coordinator, "POST", f"/api/providers/{self.pid}/relay/poll?wait=20",
                                    headers={"X-Provider-Token": self.token}, timeout=40.0)
            except Exception as e:
                self._coord_state(False, f"relay: can't reach the coordinator ({type(e).__name__})")
                self._stop.wait(backoff)
                backoff = min(backoff * 2, 15.0)
                continue
            if code != 200:
                # 409 NOT_RELAY: the first heartbeat (url "relay") hasn't landed yet; 404: unknown host
                self._stop.wait(backoff)
                backoff = min(backoff * 2, 15.0)
                continue
            backoff = 1.0
            try:
                tasks = (json.loads(body or b"{}") or {}).get("tasks") or []
            except ValueError:
                tasks = []
            for t in tasks:
                lane = copy_pool if str(t.get("path") or "").startswith("/replicas/") else pool
                lane.submit(self._relay_task, t)

    def _relay_task(self, t: dict) -> None:
        tid = str(t.get("id", ""))
        auth = {"X-Provider-Token": self.token}
        status, hdrs, out = 502, {}, b""
        try:
            data = None
            if t.get("has_body"):
                code, _, data = raw(self.coordinator, "GET", f"/api/providers/{self.pid}/relay/{tid}/body",
                                    headers=auth, timeout=600.0)
                if code != 200:
                    return  # the task is gone (timed out on the network's side)
            path = str(t.get("path") or "/")
            if not path.startswith("/"):
                path = "/" + path
            req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data=data,
                                         method=str(t.get("method") or "GET"))
            for k, v in (t.get("headers") or {}).items():
                req.add_header(str(k), str(v))
            try:
                with _LOCAL.open(req, timeout=600.0) as r:
                    status, out = r.status, r.read()
                    hdrs = {k.lower(): v for k, v in r.headers.items() if k.lower() in RELAY_HEADERS}
            except urllib.error.HTTPError as e:
                status, out = e.code, e.read() or b""
                hdrs = {k.lower(): v for k, v in (e.headers or {}).items() if k.lower() in RELAY_HEADERS}
        except Exception as e:
            log.warning("relay task %s failed here (%s)", tid, type(e).__name__)
            status, hdrs, out = 502, {"content-type": "application/json"}, json.dumps(
                {"error": {"code": "HOST_ERROR", "message": type(e).__name__}}).encode()
        try:
            raw(self.coordinator, "POST", f"/api/providers/{self.pid}/relay/{tid}/result", data=out,
                headers={**auth, "X-Relay-Status": str(status), "X-Relay-Headers": json.dumps(hdrs),
                         "Content-Type": "application/octet-stream"}, timeout=600.0)
        except Exception as e:
            log.warning("couldn't send relay result %s (%s)", tid, type(e).__name__)

    def stop(self) -> None:
        self._stop.set()
        self._kick.set()
        if self.server:
            self.server.shutdown()
            self.server.server_close()

    # ------------------------------------------------------------ demo switches
    DAMAGING = ("tamper", "bitrot", "wipe")

    def demo(self, action: str) -> tuple[int, dict]:
        # CONTRACT-CHANGES #10: copies can only be damaged on purpose while the network says it's in demo mode.
        # offline/online stay allowed: AROM Host's Pause button uses them on every network.
        if action in self.DAMAGING and self.demo_mode is not True:
            why = ("the network hasn't confirmed demo mode yet" if self.demo_mode is None
                   else "this network isn't in demo mode")
            log.warning("refused demo %s: %s", action, why)
            return 409, {"error": {"code": "NOT_DEMO_MODE", "message": f"{why}, so copies can't be damaged on purpose"}}
        if action == "offline":
            self.forced = "offline"
            log.info("forced OFF (demo)")
            return 200, {"forced": "offline"}
        if action == "online":
            self.forced = None
            self._kick.set()
            log.info("back to following the schedule (demo)")
            return 200, {"forced": None}
        ids = self.replica_ids()
        if action == "wipe":
            for fid in ids:
                for p in (*self._paths(fid), self._read_path(fid)):
                    p.unlink(missing_ok=True)
                self._forget(fid)
            self.used_bytes = self._scan_used()
            log.info("wiped %d replicas (demo)", len(ids))
            return 200, {"deleted": len(ids)}
        if not ids:
            return 404, {"error": {"code": "NOT_FOUND", "message": "no replicas to damage"}}
        fid = random.choice(ids)
        path = self._paths(fid)[0]
        size = path.stat().st_size
        if action == "tamper":  # "ransomware": overwrite the whole copy, keep the .leaves sidecar
            with open(path, "r+b") as f:
                left = size
                while left > 0:
                    n = min(CHUNK, left)
                    f.write(os.urandom(n))
                    left -= n
            log.info("tampered with replica %s (demo)", fid)
            return 200, {"file_id": fid}
        if action == "bitrot":
            leaves = max(1, -(-size // LEAF))
            pick = random.sample(range(leaves), max(1, leaves * 2 // 100))
            with open(path, "r+b") as f:
                for i in pick:
                    off = min(size - 1, i * LEAF + random.randrange(min(LEAF, size - i * LEAF)))
                    f.seek(off)
                    b = f.read(1)
                    f.seek(off)
                    f.write(bytes([b[0] ^ 0xFF]))
            log.info("bit rot in %d leaves of replica %s (demo)", len(pick), fid)
            return 200, {"file_id": fid}
        return 400, {"error": {"code": "BAD_REQUEST", "message": "unknown demo action"}}

    # ------------------------------------------------------------ status
    def health(self) -> dict:
        return {"provider_id": self.pid, "name": self.identity.get("name"), "url": self.identity.get("url"),
                "on": self.is_on(),
                "scheduled_online": self.scheduled_online(), "forced": self.forced,
                "sim_now": self.sim_now().replace(microsecond=0).isoformat(), "used_bytes": self.used_bytes,
                "capacity_bytes": self.capacity, "replicas": len(self.replica_ids())}


# ---------------------------------------------------------------- HTTP handler

def _err(code: str, message: str) -> dict:
    return {"error": {"code": code, "message": message}}


def make_handler(agent: Agent):
    class Handler(BaseHTTPRequestHandler):
        server_version = "BZProvider/1"

        def log_message(self, fmt, *args):
            log.debug("%s %s", self.address_string(), fmt % args)

        # -- CORS: the owner's app reads replicas straight from hosts when the
        # coordinator is down (X-Read-Key), and the host app reads /health.
        def end_headers(self):
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Headers", "X-Read-Key, Content-Type")
            self.send_header("Access-Control-Allow-Methods", "GET, OPTIONS")
            super().end_headers()

        def do_OPTIONS(self):
            self.send_response(204)
            self.send_header("Access-Control-Max-Age", "600")
            self.send_header("Content-Length", "0")
            self.end_headers()

        # -- helpers
        def _json(self, code: int, body: dict) -> None:
            raw = json.dumps(body).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def _authed(self) -> bool:
            given = self.headers.get("X-Provider-Token", "")
            if not hmac.compare_digest(given.encode(), agent.token.encode()):
                self._drain()
                self._json(401, _err("UNAUTHORIZED", "bad provider token"))
                return False
            return True

        def _drain(self) -> None:
            n = int(self.headers.get("Content-Length") or 0)
            while n > 0:
                got = self.rfile.read(min(CHUNK, n))
                if not got:
                    break
                n -= len(got)

        def _online(self) -> bool:
            if not agent.is_on():
                self._drain()
                self._json(503, _err("OFFLINE", f"this device is off ({agent.why()})"))
                return False
            return True

        def _fid(self) -> str | None:
            fid = self.path.split("?")[0].rsplit("/", 1)[-1]
            if not HEX32.match(fid):
                self._drain()
                self._json(400, _err("BAD_REQUEST", "bad file id"))
                return None
            return fid

        def _route(self) -> str:
            return self.path.split("?")[0]

        # -- GET
        def do_GET(self):
            path = self._route()
            if path == "/":
                return self._status_page()
            if path == "/health":
                return self._json(200, agent.health())
            if path.startswith("/replicas/"):
                fid = self._fid()
                if fid is None:
                    return
                read_key = self.headers.get("X-Read-Key", "")  # the file's owner, without the coordinator
                if read_key and not agent.owner_may_read(fid, read_key):
                    return self._json(403, _err("FORBIDDEN", "wrong read key for this file"))
                if not ((read_key or self._authed()) and self._online()):
                    return
                p = agent._paths(fid)[0]
                if not p.exists():
                    return self._json(404, _err("NOT_FOUND", "no such replica"))
                size = p.stat().st_size
                self.send_response(200)
                self.send_header("Content-Type", "application/octet-stream")
                self.send_header("Content-Length", str(size))
                self.end_headers()
                with open(p, "rb") as f:
                    while chunk := f.read(CHUNK):
                        self.wfile.write(chunk)
                log.info("served replica %s (%d bytes)", fid, size)
                return
            self._json(404, _err("NOT_FOUND", "unknown path"))

        # -- PUT /replicas/{id}
        def do_PUT(self):
            if not self._route().startswith("/replicas/"):
                self._drain()
                return self._json(404, _err("NOT_FOUND", "unknown path"))
            if not (self._authed() and self._online()):
                return
            fid = self._fid()
            if fid is None:
                return
            want_sha = (self.headers.get("X-SHA256") or "").lower()
            want_root = (self.headers.get("X-Merkle-Root") or "").lower()
            try:
                size = int(self.headers["Content-Length"])
            except (KeyError, ValueError):
                return self._json(400, _err("BAD_REQUEST", "Content-Length is required"))
            final, side = agent._paths(fid)
            if final.exists() and want_sha and final.stat().st_size == size:
                if hashlib.sha256(final.read_bytes()).hexdigest() == want_sha:
                    self._drain()
                    agent._save_read_hash(fid, self.headers.get("X-Read-Hash"))
                    return self._json(200, {"stored_bytes": size})
            if agent.used_bytes + size > agent.capacity:
                self._drain()
                return self._json(507, _err("INSUFFICIENT_SPACE", "not enough space offered on this device"))
            tmp = final.with_suffix(".bz1.tmp")
            sha = hashlib.sha256()
            leaves: list[bytes] = []
            buf = b""
            left = size
            try:
                with open(tmp, "wb") as out:
                    while left > 0:
                        chunk = self.rfile.read(min(CHUNK, left))
                        if not chunk:
                            raise ConnectionError("upload cut short")
                        left -= len(chunk)
                        sha.update(chunk)
                        out.write(chunk)
                        buf += chunk
                        whole = len(buf) // LEAF * LEAF
                        for o in range(0, whole, LEAF):
                            leaves.append(merkle.leaf_hash(buf[o:o + LEAF]))
                        buf = buf[whole:]
                if buf:
                    leaves.append(merkle.leaf_hash(buf))
                with open(tmp, "rb") as f:
                    head = f.read(32)
                if not bz1_container_ok(head, size):
                    tmp.unlink(missing_ok=True)
                    return self._json(400, _err("BAD_CONTAINER", "only encrypted BZ1 containers are stored"))
                if not leaves or sha.hexdigest() != want_sha:
                    tmp.unlink(missing_ok=True)
                    return self._json(400, _err("BAD_HASH", "sha256 doesn't match X-SHA256"))
                if merkle.root_from_leaf_hashes(leaves) != want_root:
                    tmp.unlink(missing_ok=True)
                    return self._json(400, _err("BAD_HASH", "Merkle root doesn't match X-Merkle-Root"))
                side.write_bytes(b"".join(leaves))
                agent._save_read_hash(fid, self.headers.get("X-Read-Hash"))
                os.replace(tmp, final)
            except Exception:
                tmp.unlink(missing_ok=True)
                raise
            agent._forget(fid)
            agent.used_bytes = agent._scan_used()
            log.info("stored replica %s (%d bytes)", fid, size)
            self._json(201, {"stored_bytes": size})

        # -- DELETE /replicas/{id}
        def do_DELETE(self):
            if not self._route().startswith("/replicas/"):
                return self._json(404, _err("NOT_FOUND", "unknown path"))
            if not (self._authed() and self._online()):
                return
            fid = self._fid()
            if fid is None:
                return
            for p in (*agent._paths(fid), agent._read_path(fid)):
                p.unlink(missing_ok=True)
            agent._forget(fid)
            agent.used_bytes = agent._scan_used()
            log.info("deleted replica %s", fid)
            self.send_response(204)
            self.send_header("Content-Length", "0")
            self.end_headers()

        # -- POST /audit, /demo/*
        def do_POST(self):
            path = self._route()
            if path.startswith("/demo/"):
                if not self._authed():
                    return
                self._drain()
                code, body = agent.demo(path.rsplit("/", 1)[-1])
                return self._json(code, body)
            if path != "/audit":
                self._drain()
                return self._json(404, _err("NOT_FOUND", "unknown path"))
            if not (self._authed() and self._online()):
                return
            try:
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
                fid, idx, nonce = body["file_id"], [int(i) for i in body["leaves"]], str(body["nonce"])
            except (ValueError, KeyError, TypeError):
                return self._json(400, _err("BAD_REQUEST", "send file_id, leaves and nonce"))
            data_path, side = agent._paths(fid) if HEX32.match(str(fid)) else (None, None)
            if data_path is None or not data_path.exists() or not side.exists():
                return self._json(404, _err("NOT_FOUND", "no such replica"))
            levels = agent._tree(fid)
            items = []
            with open(data_path, "rb") as f:  # leaf BYTES always come from the .bz1 file
                for i in idx:
                    if not 0 <= i < len(levels[0]):
                        return self._json(400, _err("BAD_REQUEST", f"leaf {i} out of range"))
                    f.seek(i * LEAF)
                    items.append({"leaf": i, "leaf_b64": base64.b64encode(f.read(LEAF)).decode(),
                                  "proof": proof_from_levels(levels, i)})
            self._json(200, {"file_id": fid, "nonce": nonce, "items": items})

        # -- status page
        def _status_page(self):
            h = agent.health()
            nxt = next_change(agent.schedule, agent.sim_now()) if agent.enforce else None
            nxt_txt = nxt.strftime("%a %H:%M") if nxt else "never"
            rows = "".join(f"<tr><th>{html.escape(k)}</th><td>{html.escape(str(v))}</td></tr>" for k, v in [
                ("Device", agent.identity.get("name")), ("Owner", agent.identity.get("owner_name", "")),
                ("State", ("ON" if h["on"] else "OFF") + f" ({agent.why()})"),
                ("Usage hours", agent.schedule.get("label", "")), ("Next switch", nxt_txt),
                ("Simulated time", agent.sim_now().strftime("%a %d %b %H:%M")),
                ("Address", agent.identity.get("url", "")),
                ("Copies held", h["replicas"]),
                ("Space used", f"{h['used_bytes'] / 1e6:.1f} MB of {h['capacity_bytes'] / 1e9:.1f} GB"),
                ("Coordinator", agent.coordinator)])
            page = (f"<!doctype html><meta charset=utf-8><meta http-equiv=refresh content=2>"
                    f"<title>{html.escape(str(agent.identity.get('name')))}</title>"
                    "<style>body{font:16px system-ui,sans-serif;margin:2em;background:#f6efe1;color:#14213d}"
                    "th{text-align:left;padding:4px 16px 4px 0}td{padding:4px 0}</style>"
                    f"<h1>\\0 host: {html.escape(str(agent.identity.get('name')))}</h1><table>{rows}</table>"
                    "<p>Copies here are encrypted: this device can't read them.</p>").encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(page)))
            self.end_headers()
            self.wfile.write(page)

    return Handler
