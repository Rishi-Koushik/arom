"""python -m unittest discover -s provider -p "test_*.py"   (from ROOT; standard library only)"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import pathlib
import shutil
import socket
import struct
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from provider import __main__ as cli  # noqa: E402
from provider.agent import Agent, auto_host, ip_towards, proof_from_levels, tree_levels  # noqa: E402
from shared import merkle  # noqa: E402

PRESETS = json.loads((ROOT / "shared" / "presets.json").read_text(encoding="utf-8"))


def free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


class FakeCoordinator:
    def __init__(self):
        self.sim_now = "2026-12-14T10:00:00+05:30"  # Monday 10:00
        self.heartbeats = 0
        self.beats = []  # heartbeat bodies (CONTRACT-CHANGES #9: the address rides along)
        self.registered = None
        self.schedule_put = None
        self.refuse_schedule = False
        self.demo_mode = True  # CONTRACT-CHANGES #10: GET /api/clock says whether the network is in demo mode
        self.network_key = None  # CONTRACT-CHANGES #10: when set, register needs X-Network-Key
        self.register_headers = None
        fc = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _json(self, code, body):
                raw = json.dumps(body).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def do_GET(self):
                if self.path == "/api/clock":
                    return self._json(200, {"sim_now": fc.sim_now, "speed": 1, "paused": True,
                                            "real_now": "2026-12-14T04:30:00Z",
                                            **({} if fc.demo_mode is None else {"demo_mode": fc.demo_mode})})
                if self.path == "/api/presets":
                    return self._json(200, PRESETS)
                self._json(404, {})

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
                if self.path == "/api/providers/register":
                    fc.register_headers = dict(self.headers)
                    if fc.network_key and self.headers.get("X-Network-Key") != fc.network_key:
                        return self._json(403, {"error": {"code": "BAD_NETWORK_KEY", "message": "need the key"}})
                    fc.registered = body
                    return self._json(201, {"provider_id": "ab" * 16, "provider_token": "secret-token",
                                            "state": "vetting", "schedule": body["schedule"]})
                if self.path.endswith("/heartbeat"):
                    fc.heartbeats += 1
                    fc.beats.append(body)
                    return self._json(200, {"ok": True, "sim_now": fc.sim_now,
                                            **({"url": body["url"].rstrip("/")} if body.get("url") else {})})
                if self.path == "/api/ai/parse-schedule":
                    return self._json(501, {"error": {"code": "NOT_IMPLEMENTED", "message": "no AI"}})
                self._json(404, {})

            def do_PUT(self):
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
                if self.path == f"/api/providers/{'ab' * 16}/schedule":
                    if self.headers.get("X-Provider-Token") != "secret-token":
                        return self._json(401, {"error": {"code": "UNAUTHORIZED", "message": "bad provider token"}})
                    if fc.refuse_schedule:
                        return self._json(400, {"error": {"code": "BAD_REQUEST", "message": "invalid schedule"}})
                    fc.schedule_put = body
                    return self._json(200, {"schedule": body["schedule"]})
                self._json(404, {})

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def stop(self):
        self.server.shutdown()
        self.server.server_close()


def fake_bz1(n: int) -> bytes:
    """A well-formed BZ1 container with n plaintext bytes (random 'ciphertext'): what hosts accept."""
    count = max(1, -(-n // (1 << 20)))
    head = b"BZ1\x00" + bytes([1, 0, 0, 0]) + struct.pack(">IQI", 1 << 20, n, count) + bytes(8)
    return head + os.urandom(count * 28 + n)


def req(url, method="GET", data=None, headers=None):
    r = urllib.request.Request(url, data=data, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(r, timeout=5) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


class TestProvider(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="bz-prov-"))
        self.coord = FakeCoordinator()
        self.port = free_port()
        args = argparse.Namespace(coordinator=self.coord.url, port=self.port, name="Lab-PC-A", owner="Ravi",
                                  device="desktop", capacity_gb=0.001, schedule="morning",
                                  advertise_host="127.0.0.1", yes=True)
        self.identity = cli.create_account(args, self.tmp)
        self.agent = Agent(self.tmp, self.identity, self.coord.url, self.port, heartbeat_s=0.2, clock_sync_s=0.2)
        self.agent.start(host="127.0.0.1")
        self.base = f"http://127.0.0.1:{self.port}"
        self.h = {"X-Provider-Token": "secret-token"}

    def tearDown(self):
        self.agent.stop()
        self.coord.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)

    # ---- CONTRACT-CHANGES #9: the host's address can change (new Wi-Fi IP from DHCP)
    def until(self, fn, what, timeout=5.0):
        end = time.time() + timeout
        while time.time() < end:
            if fn():
                return
            time.sleep(0.05)
        self.fail(f"timed out waiting for {what}")

    def test_advertised_address(self):
        mk = lambda adv: Agent(self.tmp, dict(self.identity), self.coord.url, 9555, advertise=adv)  # noqa: E731
        self.assertIsNone(mk(None).advertised_url())               # not asked: the network keeps the old address
        self.assertEqual(mk("10.1.2.3").advertised_url(), "http://10.1.2.3:9555")           # pinned stays pinned
        self.assertEqual(mk("fd00::5").advertised_url(), "http://[fd00::5]:9555")
        self.assertEqual(mk("auto").advertised_url(), f"http://{auto_host(self.coord.url)}:9555")
        self.assertEqual(ip_towards("http://127.0.0.1:1"), "127.0.0.1")
        self.assertIsNone(ip_towards("not a url"))
        self.assertIsNone(ip_towards(""))
        # The coordinator here is on this computer: auto gives the address the Wi-Fi sees when there is one
        # (what a host registered with before #9), and 127.0.0.1 only when there's no network at all.
        self.assertRegex(auto_host(self.coord.url), r"^\d+\.\d+\.\d+\.\d+$")

    def test_heartbeat_moves_this_host_and_saves_the_new_address(self):
        self.agent.stop()
        old = dict(self.identity, url=f"http://10.9.9.9:{self.port}")  # registered on an old Wi-Fi address
        (self.tmp / "provider.json").write_text(json.dumps(old), encoding="utf-8")
        port2 = free_port()
        self.agent = Agent(self.tmp, old, self.coord.url, port2, heartbeat_s=0.2, clock_sync_s=0.2, advertise="auto")
        self.agent.start(host="127.0.0.1")
        want = f"http://{auto_host(self.coord.url)}:{port2}"
        self.until(lambda: any(b.get("url") == want for b in list(self.coord.beats)), "a heartbeat with the address")
        self.until(lambda: json.loads((self.tmp / "provider.json").read_text(encoding="utf-8"))["url"] == want,
                   "provider.json to keep the new address")
        self.assertEqual(self.agent.health()["url"], want)
        saved = json.loads((self.tmp / "provider.json").read_text(encoding="utf-8"))
        self.assertEqual((saved["provider_token"], saved["schedule"]), (old["provider_token"], old["schedule"]))

    def test_no_address_sent_unless_asked(self):
        self.until(lambda: self.coord.heartbeats >= 2, "two heartbeats")
        self.assertFalse(any("url" in b for b in list(self.coord.beats)))
        self.assertEqual(self.agent.identity["url"], f"http://127.0.0.1:{self.port}")

    def put(self, fid, data, sha=None, root=None, token="secret-token"):
        return req(f"{self.base}/replicas/{fid}", "PUT", data, {
            "X-Provider-Token": token, "X-SHA256": sha or hashlib.sha256(data).hexdigest(),
            "X-Merkle-Root": root or merkle.merkle_root(data)[0], "Content-Type": "application/octet-stream"})

    def audit(self, fid, leaves):
        code, raw = req(f"{self.base}/audit", "POST",
                        json.dumps({"file_id": fid, "leaves": leaves, "nonce": "n1"}).encode(),
                        {**self.h, "Content-Type": "application/json"})
        return code, json.loads(raw)

    def test_restart_with_new_hours_and_space_applies_them(self):
        ident = self.tmp / "provider.json"
        args = argparse.Namespace(coordinator=self.coord.url, schedule="night", capacity_gb=0.002)
        cli.apply_changes(args, json.loads(ident.read_text()), ident, self.tmp)
        self.assertEqual(self.coord.schedule_put["schedule"]["windows"][0]["start"], "22:00")  # told the network
        saved = json.loads(ident.read_text())
        self.assertEqual(saved["schedule"]["windows"][0]["start"], "22:00")
        self.assertEqual(saved["capacity_bytes"], 2_000_000)

    def test_restart_keeps_old_hours_unless_the_network_accepts_and_space_never_below_stored(self):
        self.assertEqual(self.put("cd" * 16, fake_bz1(5000))[0], 201)
        ident = self.tmp / "provider.json"
        self.coord.refuse_schedule = True
        args = argparse.Namespace(coordinator=self.coord.url, schedule="night", capacity_gb=0.000001)  # 1 KB < stored
        cli.apply_changes(args, json.loads(ident.read_text()), ident, self.tmp)
        saved = json.loads(ident.read_text())
        self.assertEqual(saved["schedule"]["windows"][0]["start"], "06:00")
        self.assertEqual(saved["capacity_bytes"], 1_000_000)
        args = argparse.Namespace(coordinator=f"http://127.0.0.1:{free_port()}", schedule="night", capacity_gb=None)
        cli.apply_changes(args, json.loads(ident.read_text()), ident, self.tmp)  # network down: unchanged, no crash
        self.assertEqual(json.loads(ident.read_text())["schedule"]["windows"][0]["start"], "06:00")

    def test_registration_writes_identity(self):
        saved = json.loads((self.tmp / "provider.json").read_text())
        self.assertEqual(saved["provider_id"], "ab" * 16)
        self.assertEqual(saved["url"], f"http://127.0.0.1:{self.port}")
        self.assertEqual(self.coord.registered["schedule"]["windows"][0]["start"], "06:00")

    def test_put_get_delete_roundtrip_and_idempotent_put(self):
        data = fake_bz1(5000)
        fid = "1" * 32
        self.assertEqual(self.put(fid, data)[0], 201)
        self.assertEqual(self.put(fid, data)[0], 200)
        self.assertEqual(req(f"{self.base}/replicas/{fid}", headers=self.h), (200, data))
        self.assertEqual(json.loads(req(f"{self.base}/health")[1])["replicas"], 1)
        self.assertEqual(req(f"{self.base}/replicas/{fid}", "DELETE", headers=self.h)[0], 204)
        self.assertEqual(req(f"{self.base}/replicas/{fid}", headers=self.h)[0], 404)

    def test_bad_hash_bad_root_and_space(self):
        data = fake_bz1(2000)
        self.assertEqual(self.put("2" * 32, data, sha="0" * 64)[0], 400)
        self.assertEqual(self.put("2" * 32, data, root="0" * 64)[0], 400)
        self.assertEqual(self.put("3" * 32, os.urandom(2_000_000))[0], 507)  # capacity is 1 MB
        self.assertEqual(list((self.tmp / "replicas").iterdir()), [])

    def test_wrong_token(self):
        self.assertEqual(self.put("4" * 32, b"abc", token="nope")[0], 401)
        self.assertEqual(req(f"{self.base}/replicas/{'4' * 32}", headers={"X-Provider-Token": "x"})[0], 401)

    def test_audit_proof_verifies_then_tamper_fails(self):
        data = fake_bz1(10 * 1024 + 300)
        fid = "5" * 32
        root = merkle.merkle_root(data)[0]
        self.put(fid, data)
        code, body = self.audit(fid, [0, 3, 10])
        self.assertEqual((code, body["nonce"], body["file_id"]), (200, "n1", fid))
        for it in body["items"]:
            self.assertTrue(merkle.verify_proof(root, it["leaf"], base64.b64decode(it["leaf_b64"]), it["proof"]))
        self.assertEqual(req(f"{self.base}/demo/tamper", "POST", b"", self.h)[0], 200)
        code, body = self.audit(fid, [0, 3, 10])
        ok = all(merkle.verify_proof(root, it["leaf"], base64.b64decode(it["leaf_b64"]), it["proof"])
                 for it in body["items"])
        self.assertFalse(ok)

    def test_schedule_off_503_and_no_heartbeats(self):
        time.sleep(0.5)
        self.assertGreater(self.coord.heartbeats, 0)
        self.coord.sim_now = "2026-12-14T20:00:00+05:30"  # morning host is off at 20:00
        time.sleep(0.5)
        before = self.coord.heartbeats
        self.assertEqual(self.put("6" * 32, fake_bz1(100))[0], 503)
        time.sleep(0.6)
        self.assertEqual(self.coord.heartbeats, before)
        h = json.loads(req(f"{self.base}/health")[1])
        self.assertEqual((h["on"], h["scheduled_online"]), (False, False))
        self.coord.sim_now = "2026-12-15T07:00:00+05:30"  # back inside its hours
        time.sleep(0.5)
        self.assertEqual(self.put("6" * 32, fake_bz1(100))[0], 201)

    def test_demo_offline_online_wipe(self):
        self.put("7" * 32, fake_bz1(3000))
        req(f"{self.base}/demo/offline", "POST", b"", self.h)
        self.assertEqual(req(f"{self.base}/replicas/{'7' * 32}", headers=self.h)[0], 503)
        req(f"{self.base}/demo/online", "POST", b"", self.h)
        self.assertEqual(req(f"{self.base}/replicas/{'7' * 32}", headers=self.h)[0], 200)
        code, raw = req(f"{self.base}/demo/wipe", "POST", b"", self.h)
        self.assertEqual(json.loads(raw), {"deleted": 1})
        self.assertIn(b"Lab-PC-A", req(f"{self.base}/")[1])

    # ---- CONTRACT-CHANGES #10 (I1): copies can be damaged on purpose only on a demo network
    def test_damaging_demo_switches_refused_outside_demo_mode(self):
        data, fid = fake_bz1(3000), "8" * 32
        self.put(fid, data)
        self.coord.demo_mode = False                       # a real network
        self.until(lambda: self.agent.demo_mode is False, "the host to read demo_mode=false")
        for action in ("tamper", "bitrot", "wipe"):
            code, raw = req(f"{self.base}/demo/{action}", "POST", b"", self.h)
            self.assertEqual((code, json.loads(raw)["error"]["code"]), (409, "NOT_DEMO_MODE"), action)
        self.assertEqual(req(f"{self.base}/replicas/{fid}", headers=self.h), (200, data))   # copy untouched
        # Pause / turn on (AROM Host) still works on a real network
        self.assertEqual(req(f"{self.base}/demo/offline", "POST", b"", self.h)[0], 200)
        self.assertEqual(req(f"{self.base}/replicas/{fid}", headers=self.h)[0], 503)
        self.assertEqual(req(f"{self.base}/demo/online", "POST", b"", self.h)[0], 200)
        self.assertEqual(req(f"{self.base}/replicas/{fid}", headers=self.h), (200, data))
        # still needs the token, as before
        self.assertEqual(req(f"{self.base}/demo/offline", "POST", b"", {"X-Provider-Token": "nope"})[0], 401)

    def test_damaging_demo_switches_refused_until_the_network_says_demo(self):
        self.agent.stop()
        self.coord.demo_mode = None                        # an older coordinator, or one not reached yet
        port2 = free_port()
        self.agent = Agent(self.tmp, self.identity, self.coord.url, port2, heartbeat_s=0.2, clock_sync_s=0.2)
        self.agent.start(host="127.0.0.1")
        base2 = f"http://127.0.0.1:{port2}"
        self.assertIsNone(self.agent.demo_mode)
        code, raw = req(f"{base2}/demo/wipe", "POST", b"", self.h)
        self.assertEqual((code, json.loads(raw)["error"]["code"]), (409, "NOT_DEMO_MODE"))
        self.coord.demo_mode = True
        self.until(lambda: self.agent.demo_mode is True, "the host to read demo_mode=true")
        self.assertEqual(req(f"{base2}/demo/wipe", "POST", b"", self.h)[0], 200)

    # ---- CONTRACT-CHANGES #10 (I3): the network key comes from env BZ_NETWORK_KEY and is only sent to register
    def test_network_key_sent_from_env_and_never_saved(self):
        self.assertNotIn("X-Network-Key", self.coord.register_headers)   # setUp: no key set, none sent
        self.coord.network_key = "k-0123456789abcdef0123456789"
        args = argparse.Namespace(coordinator=self.coord.url, port=free_port(), name="Oracle-Host-1", owner="Ravi",
                                  device="server", capacity_gb=0.001, schedule="night",
                                  advertise_host="127.0.0.1", yes=True)
        old = os.environ.get("BZ_NETWORK_KEY")
        try:
            os.environ.pop("BZ_NETWORK_KEY", None)
            with self.assertRaises(SystemExit) as no_key:
                cli.create_account(args, self.tmp / "h2")
            self.assertIn("BZ_NETWORK_KEY", str(no_key.exception))
            os.environ["BZ_NETWORK_KEY"] = "wrong"
            with self.assertRaises(SystemExit) as wrong:
                cli.create_account(args, self.tmp / "h2")
            self.assertIn("wrong", str(wrong.exception))
            os.environ["BZ_NETWORK_KEY"] = self.coord.network_key
            ident = cli.create_account(args, self.tmp / "h2")
        finally:
            if old is None:
                os.environ.pop("BZ_NETWORK_KEY", None)
            else:
                os.environ["BZ_NETWORK_KEY"] = old
        self.assertEqual(self.coord.register_headers.get("X-Network-Key"), self.coord.network_key)
        saved = (self.tmp / "h2" / "provider.json").read_text(encoding="utf-8")
        self.assertNotIn(self.coord.network_key, saved)
        self.assertNotIn(self.coord.network_key, json.dumps(ident))

    def test_refuses_anything_but_encrypted_containers(self):
        exe = b"MZ\x90\x00" + b"This program cannot be run in DOS mode." + os.urandom(3000)
        script = b"@echo off\r\necho pwned > %TEMP%\\bz_canary.txt\r\n"
        bad_len = fake_bz1(500)[:-1]  # header doesn't match the length
        for i, data in enumerate((exe, script, bad_len)):
            code, raw = self.put(f"{i:x}" * 32, data)
            self.assertEqual((code, json.loads(raw)["error"]["code"]), (400, "BAD_CONTAINER"))
        self.assertEqual(list((self.tmp / "replicas").iterdir()), [])

    def test_owner_read_key_without_coordinator_token(self):
        data, fid = fake_bz1(1500), "a" * 32
        key = os.urandom(32)
        code, _ = req(f"{self.base}/replicas/{fid}", "PUT", data, {
            "X-Provider-Token": "secret-token", "X-SHA256": hashlib.sha256(data).hexdigest(),
            "X-Merkle-Root": merkle.merkle_root(data)[0], "X-Read-Hash": hashlib.sha256(key).hexdigest()})
        self.assertEqual(code, 201)
        self.assertEqual(req(f"{self.base}/replicas/{fid}", headers={"X-Read-Key": key.hex()}), (200, data))
        self.assertEqual(req(f"{self.base}/replicas/{fid}", headers={"X-Read-Key": os.urandom(32).hex()})[0], 403)
        self.assertEqual(req(f"{self.base}/replicas/{fid}")[0], 401)
        self.assertEqual(req(f"{self.base}/replicas/{fid}", "DELETE", headers=self.h)[0], 204)
        self.assertFalse((self.tmp / "replicas" / f"{fid}.read").exists())

    def test_cached_tree_proofs_match_shared_merkle(self):
        for n in (1, 2, 3, 5, 8, 13, 100):
            leaves = [hashlib.sha256(bytes([i])).digest() for i in range(n)]
            levels = tree_levels(leaves)
            for i in range(n):
                self.assertEqual(proof_from_levels(levels, i), merkle.merkle_proof(leaves, i))


if __name__ == "__main__":
    unittest.main()
