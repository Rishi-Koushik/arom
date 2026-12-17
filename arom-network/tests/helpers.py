"""Shared helpers for module 10: start an isolated system (coordinator + hosts as real processes) and a
Python client that acts as the browser (webcrypto/reference = same keys and BZ1 format)."""
from __future__ import annotations

import base64
import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import uuid
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# Results print arrows and ticks; a Windows console (cp1252) would crash on them mid-run.
for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import httpx  # noqa: E402
from cryptography.hazmat.primitives.asymmetric import ec  # noqa: E402

from integrity.receipts import verify as verify_sig  # noqa: E402
from launcher.main import PROFILES  # noqa: E402
from webcrypto.reference import bz_reference as bz  # noqa: E402

IS_WIN = os.name == "nt"


def wait_until(fn, timeout: float = 30.0, every: float = 0.25, what: str = "condition"):
    end = time.time() + timeout
    last = None
    while time.time() < end:
        try:
            last = fn()
            if last:
                return last
        except Exception as e:  # noqa: BLE001
            last = e
        time.sleep(every)
    raise TimeoutError(f"timed out waiting for {what} (last: {last!r})")


# ---------------------------------------------------------------- the system under test

class System:
    """Coordinator + N hosts on their own ports and temp data folder (doesn't touch ROOT/data)."""

    def __init__(self, n_providers: int = 6, speed: float = 3600, port: int = 8100, base_port: int = 9100,
                 extra_config: dict | None = None):
        self.n = n_providers
        self.port, self.base_port = port, base_port
        self.tmp = Path(tempfile.mkdtemp(prefix="bz-sys-"))
        self.data = self.tmp / "data"
        cfg = {"data_dir": str(self.data), "clock": {"speed": speed}, "coordinator": {"port": port}}
        cfg.update(extra_config or {})
        (self.tmp / "cfg.json").write_text(json.dumps(cfg), encoding="utf-8")
        self.env = {**os.environ, "BZ_CONFIG": str(self.tmp / "cfg.json"), "PYTHONUNBUFFERED": "1"}
        self.base = f"http://127.0.0.1:{port}"
        self.http = httpx.Client(base_url=self.base, timeout=60)
        self.coord: subprocess.Popen | None = None
        self.hosts: dict[str, subprocess.Popen] = {}
        self.profiles = [dict(p, port=base_port + i + 1) for i, p in enumerate(PROFILES[:n_providers])]
        self._logs = []

    # ---- processes
    def _spawn(self, name: str, cmd: list[str]) -> subprocess.Popen:
        (self.tmp / "logs").mkdir(exist_ok=True)
        log = open(self.tmp / "logs" / f"{name}.log", "ab")
        self._logs.append(log)
        flags = subprocess.CREATE_NEW_PROCESS_GROUP if IS_WIN else 0
        return subprocess.Popen(cmd, cwd=ROOT, env=self.env, stdout=log, stderr=subprocess.STDOUT,
                                creationflags=flags)

    def start_coordinator(self) -> None:
        self.coord = self._spawn("coordinator", [sys.executable, "-m", "coordinator", "--port", str(self.port),
                                                 "--host", "127.0.0.1"])
        wait_until(lambda: self.http.get("/api/clock").status_code == 200, 20, what="coordinator")

    def stop_coordinator(self) -> None:
        if self.coord and self.coord.poll() is None:
            self.coord.terminate()
            self.coord.wait(10)

    def start(self) -> "System":
        self.start_coordinator()
        for i, p in enumerate(self.profiles, 1):
            self.hosts[p["name"]] = self._spawn(p["name"], [
                sys.executable, "-m", "provider", "--coordinator", self.base, "--port", str(p["port"]),
                "--data-dir", str(self.tmp / "providers" / f"p{i}"), "--name", p["name"], "--owner", p["owner"],
                "--device", p["device"], "--capacity-gb", str(p["gb"]), "--schedule", p["schedule"],
                "--advertise-host", "127.0.0.1", "--yes"])
        names = {p["name"] for p in self.profiles}
        wait_until(lambda: names <= {p["name"] for p in self.providers()}, 25, what="hosts to register")
        return self

    def stop(self) -> None:
        procs = [self.coord, *self.hosts.values()]
        for p in procs:
            if p and p.poll() is None:
                p.terminate()
        for p in procs:
            if p:
                try:
                    p.wait(10)
                except subprocess.TimeoutExpired:
                    p.kill()
        for log in self._logs:
            log.close()
        self.http.close()
        shutil.rmtree(self.tmp, ignore_errors=True)

    # ---- API shortcuts
    def providers(self) -> list[dict]:
        return self.http.get("/api/providers").json()["providers"]

    def pid(self, name: str) -> str:
        return next(p["provider_id"] for p in self.providers() if p["name"] == name)

    def name_of(self, pid: str) -> str:
        return next(p["name"] for p in self.providers() if p["provider_id"] == pid)

    def provider(self, name: str) -> dict:
        return next(p for p in self.providers() if p["name"] == name)

    def token(self, name: str) -> str:
        i = next(i for i, p in enumerate(self.profiles, 1) if p["name"] == name)
        return json.loads((self.tmp / "providers" / f"p{i}" / "provider.json").read_text())["provider_token"]

    def demo(self, name: str, action: str) -> httpx.Response:
        return self.http.post(f"/api/demo/providers/{self.pid(name)}/{action}")

    def clock(self, **body) -> dict:
        return self.http.post("/api/clock", json=body).json()

    def sim_now(self) -> datetime:
        return datetime.fromisoformat(self.http.get("/api/clock").json()["sim_now"])

    def goto(self, hour: int, minute: int = 0, paused: bool = True, settle: float = 3.0) -> datetime:
        """Move the clock FORWARD to the next hh:mm and (by default) pause there; hosts follow within ~2 s."""
        now = self.sim_now()
        target = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if target <= now:
            target += timedelta(days=1)
        self.clock(sim_now=target.isoformat(), paused=paused)
        time.sleep(settle)
        return target

    def db(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.data / "coordinator.db"), timeout=5)
        conn.row_factory = sqlite3.Row
        return conn

    def query(self, sql: str, args=()) -> list[sqlite3.Row]:
        conn = self.db()
        try:
            return conn.execute(sql, args).fetchall()
        finally:
            conn.close()

    def replica_status(self, file_id: str) -> dict[str, str]:
        rows = self.query("SELECT p.name, r.status FROM replicas r JOIN providers p ON p.id=r.provider_id "
                          "WHERE r.file_id=?", (file_id,))
        return {r["name"]: r["status"] for r in rows}

    def staged(self, file_id: str) -> bool:
        return (self.data / "staging" / f"{file_id}.bz1").exists()

    def cycle_until(self, pred, hours=(7, 15, 23), rounds: int = 4, settle: float = 4.0, what: str = "condition"):
        """Walk the clock through the three shifts until pred() holds (each shift gives its hosts a turn)."""
        for _ in range(rounds):
            for h in hours:
                self.goto(h, settle=0.5)
                end = time.time() + settle
                while time.time() < end:
                    if pred():
                        return True
                    time.sleep(0.3)
        raise TimeoutError(f"{what} never happened while cycling through the shifts")


# ---------------------------------------------------------------- the "browser"

class Client:
    def __init__(self, base: str, verify_tls: bool = True):
        self.http = httpx.Client(base_url=base, timeout=120, verify=verify_tls)
        self.token = self.user_id = None
        self.enc_key: bytes | None = None
        self.salt: str | None = None
        self.auth_key_b64: str | None = None

    def _h(self) -> dict:
        return {"Authorization": f"Bearer {self.token}"}

    def signup(self, name: str, password: str) -> dict:
        salt = bz.new_user_salt()
        keys = bz.derive_user_keys(password, salt)
        r = self.http.post("/api/users/register", json={"name": name, "salt": salt, "auth_key": keys["auth_key_b64"]})
        r.raise_for_status()
        self.token, self.user_id, self.enc_key = r.json()["token"], r.json()["user_id"], keys["enc_key"]
        self.salt, self.auth_key_b64 = salt, keys["auth_key_b64"]
        return r.json()

    def login(self, name: str, password: str) -> dict:
        salt = self.http.get("/api/users/salt", params={"name": name})
        salt.raise_for_status()
        keys = bz.derive_user_keys(password, salt.json()["salt"])
        self.salt = salt.json()["salt"]
        return self.login_with_keys(name, keys["auth_key_b64"], keys["enc_key"])

    def login_with_keys(self, name: str, auth_key_b64: str, enc_key: bytes) -> dict:
        """Log in with already-derived keys (from the password, or from a recovery kit)."""
        r = self.http.post("/api/users/login", json={"name": name, "auth_key": auth_key_b64})
        r.raise_for_status()
        self.token, self.user_id, self.enc_key = r.json()["token"], r.json()["user_id"], enc_key
        self.auth_key_b64 = auth_key_b64
        return r.json()

    def upload(self, data: bytes, name: str) -> dict:
        fid = bz.new_file_id()
        res = bz.encrypt(data, self.enc_key, fid, name)
        r = self.http.put(f"/api/files/{fid}", content=res["container"], headers={
            **self._h(), "Content-Type": "application/octet-stream", "X-Enc-Name": res["enc_name"],
            "X-SHA256": res["sha256"], "X-Read-Hash": bz.read_hash(self.enc_key, fid)})
        if r.status_code != 201:
            raise RuntimeError(f"upload failed: {r.status_code} {r.text}")
        return r.json()

    def files(self) -> list[dict]:
        return self.http.get("/api/files", headers=self._h()).json()["files"]

    def file(self, fid: str) -> dict:
        return self.http.get(f"/api/files/{fid}", headers=self._h()).json()

    def name_of(self, info: dict) -> str:
        return bz.decrypt_name(info["enc_name"], bz.file_key(self.enc_key, info["file_id"]))

    def download(self, fid: str, enc_name: str | None = None) -> tuple[bytes, str | None, str]:
        r = self.http.get(f"/api/files/{fid}/blob", headers=self._h())
        if r.status_code != 200:
            raise RuntimeError(f"download failed: {r.status_code} {r.text}")
        data, name = bz.decrypt(r.content, self.enc_key, fid, enc_name)
        return data, name, r.headers.get("X-Served-By", "")

    def download_direct(self, fid: str, holders: list[dict], enc_name: str | None = None,
                        sha256: str | None = None) -> tuple[bytes, str | None, str]:
        """Coordinator down? Ask each holder directly, proving ownership with the file's read key.
        AES-GCM (and the sha256 when known) rejects any bad copy, so a lying host can't slip anything in."""
        key = bz.read_key(self.enc_key, fid).hex()
        tried = []
        for h in holders:
            try:
                r = httpx.get(f"{h['url'].rstrip('/')}/replicas/{fid}", headers={"X-Read-Key": key}, timeout=30)
                if r.status_code != 200:
                    tried.append(f"{h.get('name')}: HTTP {r.status_code}")
                    continue
                if sha256 and hashlib.sha256(r.content).hexdigest() != sha256:
                    tried.append(f"{h.get('name')}: bad copy")
                    continue
                data, name = bz.decrypt(r.content, self.enc_key, fid, enc_name)
                return data, name, h.get("name", h["url"])
            except (httpx.HTTPError, bz.BZ1Error) as e:
                tried.append(f"{h.get('name')}: {type(e).__name__}")
        raise RuntimeError("no holder could serve it directly: " + "; ".join(tried))

    def verify(self, fid: str) -> dict:
        return self.http.post(f"/api/files/{fid}/verify", headers=self._h()).json()

    def delete(self, fid: str) -> int:
        return self.http.delete(f"/api/files/{fid}", headers=self._h()).status_code

    def receipt_ok(self, fid: str) -> bool:
        rc = self.http.get(f"/api/files/{fid}/receipt", headers=self._h()).json()
        jwk = self.http.get("/api/receipt-key").json()
        x = int.from_bytes(base64.urlsafe_b64decode(jwk["x"] + "=="), "big")
        y = int.from_bytes(base64.urlsafe_b64decode(jwk["y"] + "=="), "big")
        pub = ec.EllipticCurvePublicNumbers(x, y, ec.SECP256R1()).public_key()
        parsed = json.loads(rc["receipt_canonical"])
        return verify_sig(pub, rc["receipt_canonical"], rc["receipt_sig"]) and parsed["file_id"] == fid

    def location_changes(self, since=None) -> dict:
        params = {} if since is None else {"since": since}
        return self.http.get("/api/location-changes", params=params, headers=self._h()).json()


def unique(prefix: str = "user") -> str:
    return f"{prefix}-{uuid.uuid4().hex[:6]}"
