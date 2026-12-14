"""Internet hardening, end to end with real processes (CONTRACT-CHANGES #10: I1, I2, I3).

  python tests\\internet_test.py      (from ROOT; about 20 s; ports 8490 and 9491)

A network in real mode (demo_mode false) with a network key, as on the Oracle Cloud VM, and a real host agent:

1. The clock tells hosts the mode (demo_mode false).
2. I3: a host with no key, or the wrong key, can't join, and says why; with the right key it joins. The key is
   never saved in provider.json and never written to either log.
3. I1: on this real network the host refuses tamper, bit rot and wipe (409 NOT_DEMO_MODE) and its copy stays intact;
   Pause (offline / online) still works; the coordinator's own /api/demo route is refused too.
4. I2: the 11th sign-up from one address in an hour is refused; after 10 wrong passwords, the 11th try is refused
   (429 RATE_LIMITED with a wait), even with the right password.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import struct
import subprocess
import sys
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent))

from helpers import Client, System, unique, wait_until  # noqa: E402
from shared import merkle  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RESULTS: list[bool] = []
KEY ="itest-" + os.urandom(18).hex()
HOST_PORT = 9491


def check(ok, what, detail=""):
    RESULTS.append(bool(ok))
    print(f"{'PASS' if ok else 'FAIL'}  {what}" + (f"  ({detail})" if detail else ""), flush=True)


def fake_bz1(n: int) -> bytes:
    """A well-formed BZ1 container (random 'ciphertext'): what hosts accept."""
    count = max(1, -(-n // (1 << 20)))
    head = b"BZ1\x00" + bytes([1, 0, 0, 0]) + struct.pack(">IQI", 1 << 20, n, count) + bytes(8)
    return head + os.urandom(count * 28 + n)


def host_cmd(s: System, folder: str) -> list[str]:
    return [sys.executable, "-m", "provider", "--coordinator", s.base, "--port", str(HOST_PORT),
            "--data-dir", str(s.tmp / folder), "--name", "Cloud-Host-1", "--owner", "Owner", "--device", "server",
            "--capacity-gb", "0.01", "--schedule", "night", "--no-enforce-schedule",
            "--advertise-host", "127.0.0.1", "--yes"]


def run_host_once(s: System, folder: str, key: str | None) -> tuple[int, str]:
    env = {k: v for k, v in s.env.items() if k != "BZ_NETWORK_KEY"}
    if key is not None:
        env["BZ_NETWORK_KEY"] = key
    p = subprocess.run(host_cmd(s, folder), cwd=ROOT, env=env, capture_output=True, text=True, timeout=30)
    return p.returncode, (p.stdout + p.stderr)


def main() -> int:
    s = System(n_providers=0, speed=1, port=8490, base_port=9490, extra_config={"demo_mode": False})
    s.env["BZ_NETWORK_KEY"] = KEY          # the coordinator's key, as in /etc/arom/coordinator.env on the VM
    host = None
    try:
        s.start_coordinator()
        clock = s.http.get("/api/clock").json()
        check(clock.get("demo_mode") is False, "the clock tells hosts this network is in real mode",
              f"demo_mode={clock.get('demo_mode')!r}")

        # ---- I3: the network key
        code, out = run_host_once(s, "nokey", None)
        check(code != 0 and "BZ_NETWORK_KEY" in out and not s.providers(),
              "a host without the network key can't join, and is told to set BZ_NETWORK_KEY", f"exit {code}")
        code, out = run_host_once(s, "wrongkey", "not-the-key")
        check(code != 0 and "wrong" in out and not s.providers(), "a host with the wrong key can't join",
              f"exit {code}")
        r = httpx.post(f"{s.base}/api/providers/register", json={"name": "x"})
        check(r.status_code == 403 and r.json()["error"]["code"] == "BAD_NETWORK_KEY",
              "a stranger's register call gets 403 BAD_NETWORK_KEY before anything else", f"HTTP {r.status_code}")

        env = {**s.env, "BZ_NETWORK_KEY": KEY}
        (s.tmp / "logs").mkdir(exist_ok=True)
        host_log = open(s.tmp / "logs" / "host.log", "ab")
        s._logs.append(host_log)
        host = subprocess.Popen(host_cmd(s, "host"), cwd=ROOT, env=env,
                                stdout=host_log, stderr=subprocess.STDOUT,
                                creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0)
        s.hosts["Cloud-Host-1"] = host
        try:
            wait_until(lambda: [p for p in s.providers() if p["name"] == "Cloud-Host-1"], 20, what="the host to join")
        except TimeoutError as e:
            print(f"      {e}")
        joined = [p for p in s.providers() if p["name"] == "Cloud-Host-1"]
        check(len(joined) == 1, "a host with the right key joins")
        ident_text = (s.tmp / "host" / "provider.json").read_text(encoding="utf-8") if joined else ""
        check(joined and KEY not in ident_text, "the key is not saved in the host's provider.json")
        if not joined:
            raise SystemExit("cannot continue without the host")
        ident = json.loads(ident_text)
        hbase, tok = f"http://127.0.0.1:{HOST_PORT}", {"X-Provider-Token": ident["provider_token"]}
        wait_until(lambda: httpx.get(f"{hbase}/health", timeout=3).status_code == 200, 10, what="host /health")

        # ---- I1: the host's damaging demo switches on a real network
        data, fid = fake_bz1(5000), "c" * 32
        r = httpx.put(f"{hbase}/replicas/{fid}", content=data, timeout=10, headers={
            **tok, "X-SHA256": hashlib.sha256(data).hexdigest(), "X-Merkle-Root": merkle.merkle_root(data)[0]})
        check(r.status_code == 201, "the host stores a copy", f"HTTP {r.status_code}")
        answers = {}
        for action in ("tamper", "bitrot", "wipe"):
            r = httpx.post(f"{hbase}/demo/{action}", headers=tok, timeout=5)
            answers[action] = (r.status_code, (r.json().get("error") or {}).get("code"))
        check(all(a == (409, "NOT_DEMO_MODE") for a in answers.values()),
              "with its token, tamper / bitrot / wipe are refused on a real network", str(answers))
        got = httpx.get(f"{hbase}/replicas/{fid}", headers=tok, timeout=10)
        check(got.status_code == 200 and got.content == data, "the copy is intact afterwards")
        off = httpx.post(f"{hbase}/demo/offline", headers=tok, timeout=5).status_code
        off_get = httpx.get(f"{hbase}/replicas/{fid}", headers=tok, timeout=10).status_code
        on = httpx.post(f"{hbase}/demo/online", headers=tok, timeout=5).status_code
        on_get = httpx.get(f"{hbase}/replicas/{fid}", headers=tok, timeout=10).status_code
        check((off, off_get, on, on_get) == (200, 503, 200, 200), "Pause still works (offline → 503, online → 200)",
              f"{off}/{off_get}/{on}/{on_get}")
        r = s.http.post(f"/api/demo/providers/{joined[0]['provider_id']}/wipe")
        check(r.status_code == 409, "the coordinator's /api/demo route is refused too", f"HTTP {r.status_code}")

        # ---- I2: sign-up and login limits (all from 127.0.0.1)
        owner = unique("owner") + "@example.com"
        c = Client(s.base)
        c.signup(owner, "internet test password 7")       # sign-up 1 of 10
        codes = []
        for i in range(9):                                # sign-ups 2..10
            codes.append(s.http.post("/api/users/register", json={
                "name": unique("u") + "@example.com", "salt": base64.b64encode(os.urandom(16)).decode(),
                "auth_key": base64.b64encode(os.urandom(32)).decode()}).status_code)
        r = s.http.post("/api/users/register", json={
            "name": unique("u") + "@example.com", "salt": base64.b64encode(os.urandom(16)).decode(),
            "auth_key": base64.b64encode(os.urandom(32)).decode()})
        check(codes == [201] * 9 and r.status_code == 429 and r.json()["error"]["code"] == "RATE_LIMITED",
              "the 11th sign-up from one address in an hour gets 429 RATE_LIMITED", f"HTTP {r.status_code}")

        wrong = [s.http.post("/api/users/login", json={
            "name": owner, "auth_key": base64.b64encode(os.urandom(32)).decode()}).status_code for _ in range(10)]
        r = s.http.post("/api/users/login", json={"name": owner, "auth_key": base64.b64encode(os.urandom(32)).decode()})
        wait_s = r.json().get("retry_after_s", 0) if r.status_code == 429 else 0
        check(wrong == [401] * 10 and r.status_code == 429 and 0 < wait_s <= 15 * 60 + 1,
              "after 10 wrong passwords the 11th try gets 429 with a wait of up to 15 min", f"wait {wait_s} s")
        r = s.http.post("/api/users/login", json={"name": owner, "auth_key": c.auth_key_b64})
        check(r.status_code == 429, "even the right password waits until then", f"HTTP {r.status_code}")

        # ---- nothing secret in the logs
        logs = "".join((s.tmp / "logs" / n).read_text(encoding="utf-8", errors="replace")
                       for n in ("coordinator.log", "host.log"))
        check("network key: set" in logs and KEY not in logs, "the network logs that a key is set, never the key")
        check(owner not in logs, "no account name in the logs")
    finally:
        s.stop()
    print(f"\n{sum(RESULTS)}/{len(RESULTS)} checks passed")
    return 0 if all(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
