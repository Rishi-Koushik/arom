"""Module 01 tests: python -m unittest discover -s coordinator -p "test_*.py"  (run from ROOT)

Each test gets a fresh temp data folder through BZ_CONFIG. No network: integrity is replaced by a stand-in,
or the fallback's HTTP calls go to an httpx MockTransport.
"""
from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import logging
import os
import pathlib
import shutil
import struct
import sys
import tempfile
import time
import unittest
import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import httpx  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from coordinator import db as dbmod  # noqa: E402
from coordinator import fallbacks  # noqa: E402
from coordinator.app import create_app  # noqa: E402
from coordinator.modules import Modules  # noqa: E402
from shared.config import load_config  # noqa: E402

PRESETS = fallbacks.BUILTIN_PRESETS


def bz1(plain_len: int = 50, chunk_size: int = 1 << 20, magic: bytes = b"BZ1\x00") -> bytes:
    """A structurally valid BZ1 container (random bytes; it doesn't need to decrypt)."""
    count = max(1, -(-plain_len // chunk_size))
    header = magic + bytes([1, 0, 0, 0]) + struct.pack(">IQI", chunk_size, plain_len, count) + bytes(8)
    body = b""
    remaining = plain_len
    for _ in range(count):
        n = min(chunk_size, remaining)
        remaining -= n
        body += os.urandom(12 + n + 16)
    return header + body


def b64(b: bytes) -> str:
    return base64.b64encode(b).decode()


def offline_integrity():
    """Integrity stand-in that never touches the network: copies stay pending, staging stays."""
    async def deliver_now(ctx, file_id):
        return None

    async def fetch_replica(ctx, file_id):
        return None

    return SimpleNamespace(**{**vars(fallbacks.integrity), "deliver_now": deliver_now,
                              "fetch_replica": fetch_replica})


class Base(unittest.TestCase):
    speed = 360
    demo = True
    loops = False
    extra_cfg: dict = {}

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="bz-test-")
        cfg_path = pathlib.Path(self.tmp) / "cfg.json"
        cfg_path.write_text(json.dumps({"data_dir": str(pathlib.Path(self.tmp) / "data"),
                                        "demo_mode": self.demo, "clock": {"speed": self.speed}, **self.extra_cfg}))
        self._old_env = os.environ.get("BZ_CONFIG")
        os.environ["BZ_CONFIG"] = str(cfg_path)
        self.mods = Modules(integrity=offline_integrity())
        self.app = create_app(load_config(), self.mods, start_loops=self.loops)
        self.ctx = self.app.state.ctx
        self.client = TestClient(self.app)
        self.client.__enter__()

    def tearDown(self):
        self.client.__exit__(None, None, None)
        if self._old_env is None:
            os.environ.pop("BZ_CONFIG", None)
        else:
            os.environ["BZ_CONFIG"] = self._old_env
        shutil.rmtree(self.tmp, ignore_errors=True)

    # helpers
    def user(self, name="asha", key=b"k" * 32):
        r = self.client.post("/api/users/register", json={"name": name, "salt": b64(b"s" * 16), "auth_key": b64(key)})
        self.assertEqual(r.status_code, 201, r.text)
        return r.json()["user_id"], {"Authorization": f"Bearer {r.json()['token']}"}

    def provider(self, name, preset, port):
        r = self.client.post("/api/providers/register", json={
            "name": name, "owner_name": "Ravi", "device_type": "desktop", "url": f"http://10.0.0.5:{port}",
            "capacity_bytes": 10**9, "schedule": PRESETS[preset]})
        self.assertEqual(r.status_code, 201, r.text)
        return r.json()

    def three_providers(self):
        return [self.provider("Lab-PC-A", "morning", 9001), self.provider("Hostel-Laptop-B", "evening", 9002),
                self.provider("Library-Desktop-C", "night", 9003)]

    def upload(self, headers, data=None, file_id=None, sha=None, name=b"enc-name"):
        data = data if data is not None else bz1()
        file_id = file_id or uuid.uuid4().hex
        h = {**headers, "Content-Type": "application/octet-stream", "X-Enc-Name": b64(name),
             "X-SHA256": sha or hashlib.sha256(data).hexdigest()}
        return file_id, self.client.put(f"/api/files/{file_id}", content=data, headers=h)


class TestUsers(Base):
    def test_register_login_and_wrong_key(self):
        uid, _ = self.user()
        self.assertEqual(self.client.get("/api/users/salt", params={"name": "asha"}).json()["salt"], b64(b"s" * 16))
        # CONTRACT-CHANGES #8: no account → a stand-in salt, not 404 (checked in detail in TestPrivacy)
        self.assertEqual(self.client.get("/api/users/salt", params={"name": "nobody"}).status_code, 200)
        ok = self.client.post("/api/users/login", json={"name": "asha", "auth_key": b64(b"k" * 32)})
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(ok.json()["user_id"], uid)
        bad = self.client.post("/api/users/login", json={"name": "asha", "auth_key": b64(b"x" * 32)})
        self.assertEqual(bad.status_code, 401)
        self.assertEqual(bad.json()["error"]["code"], "UNAUTHORIZED")

    def test_server_stores_only_hash_of_auth_key(self):
        self.user(key=b"secret-key-bytes" * 2)
        conn = self.ctx.db()
        row = conn.execute("SELECT * FROM users").fetchone()
        conn.close()
        self.assertEqual(row["auth_hash"], hashlib.sha256(b"secret-key-bytes" * 2).hexdigest())

    def test_duplicate_name(self):
        self.user()
        r = self.client.post("/api/users/register", json={"name": "asha", "salt": b64(b"s" * 16),
                                                          "auth_key": b64(b"k" * 32)})
        self.assertEqual(r.status_code, 409)
        self.assertEqual(r.json()["error"]["code"], "EXISTS")


class TestUpload(Base):
    def test_no_providers(self):
        _, h = self.user()
        fid, r = self.upload(h)
        self.assertEqual(r.status_code, 503)
        self.assertEqual(r.json()["error"]["code"], "NO_PROVIDERS")
        self.assertEqual(list(self.ctx.staging_dir.iterdir()), [])

    def test_upload_places_three_holders(self):
        _, h = self.user()
        provs = self.three_providers()
        fid, r = self.upload(h)
        self.assertEqual(r.status_code, 201, r.text)
        info = r.json()
        for k in ("file_id", "enc_name", "size_cipher", "sha256", "merkle_root", "status", "created_sim",
                  "good_copies", "online_copies_now", "holders", "coverage",
                  "receipt", "receipt_canonical", "receipt_sig"):
            self.assertIn(k, info)
        self.assertEqual(info["file_id"], fid)
        self.assertEqual(info["status"], "staging")
        self.assertEqual({x["provider_id"] for x in info["holders"]}, {p["provider_id"] for p in provs})
        for holder in info["holders"]:  # CONTRACT-CHANGES #1: location record
            self.assertEqual(holder["device_type"], "desktop")
            self.assertTrue(holder["url"].startswith("http://10.0.0.5:900"))
            for k in ("name", "replica_status", "status", "scheduled_now"):
                self.assertIn(k, holder)
        self.assertEqual(json.loads(info["receipt_canonical"]), info["receipt"])
        self.assertEqual(info["receipt"]["holders"], sorted(p["provider_id"] for p in provs))
        self.assertTrue((self.ctx.staging_dir / f"{fid}.bz1").exists())

    def test_bad_hash_bad_magic_bad_length_duplicate_and_auth(self):
        _, h = self.user()
        self.three_providers()
        _, r = self.upload(h, sha="0" * 64)
        self.assertEqual((r.status_code, r.json()["error"]["code"]), (400, "BAD_HASH"))
        _, r = self.upload(h, data=bz1(magic=b"ZIP\x00"))
        self.assertEqual((r.status_code, r.json()["error"]["code"]), (400, "BAD_CONTAINER"))
        _, r = self.upload(h, data=bz1() + b"extra")
        self.assertEqual((r.status_code, r.json()["error"]["code"]), (400, "BAD_CONTAINER"))
        fid, r = self.upload(h)
        self.assertEqual(r.status_code, 201)
        _, r = self.upload(h, file_id=fid)
        self.assertEqual((r.status_code, r.json()["error"]["code"]), (409, "EXISTS"))
        _, r = self.upload({})
        self.assertEqual(r.status_code, 401)
        _, r = self.upload(h, file_id="NOT-HEX")
        self.assertEqual(r.status_code, 400)
        leftovers = [p.name for p in self.ctx.staging_dir.iterdir() if p.suffix == ".part"]
        self.assertEqual(leftovers, [])

    def test_too_large(self):
        _, h = self.user()
        self.three_providers()
        self.ctx.config["max_file_mb"] = 0
        _, r = self.upload(h)
        self.assertEqual((r.status_code, r.json()["error"]["code"]), (413, "TOO_LARGE"))


class TestFiles(Base):
    def test_list_details_privacy_download_delete(self):
        _, h1 = self.user("asha")
        _, h2 = self.user("bilal")
        self.three_providers()
        data = bz1(3000)
        fid, r = self.upload(h1, data=data)
        self.assertEqual(r.status_code, 201)

        files = self.client.get("/api/files", headers=h1).json()["files"]
        self.assertEqual([f["file_id"] for f in files], [fid])
        self.assertEqual(self.client.get("/api/files", headers=h2).json()["files"], [])
        self.assertEqual(self.client.get(f"/api/files/{fid}", headers=h2).status_code, 404)

        d = self.client.get(f"/api/files/{fid}", headers=h1).json()
        self.assertEqual(len(d["replicas"]), 3)
        self.assertEqual(d["recent_audits"], [])

        blob = self.client.get(f"/api/files/{fid}/blob", headers=h1)
        self.assertEqual(blob.status_code, 200)
        self.assertEqual(blob.headers["X-Served-By"], "staging")
        self.assertEqual(blob.content, data)

        v = self.client.post(f"/api/files/{fid}/verify", headers=h1).json()
        self.assertEqual(len(v["holders"]), 3)

        rc = self.client.get(f"/api/files/{fid}/receipt", headers=h1).json()
        self.assertEqual(rc["receipt"]["file_id"], fid)

        self.assertEqual(self.client.delete(f"/api/files/{fid}", headers=h1).status_code, 204)
        self.assertEqual(self.client.get("/api/files", headers=h1).json()["files"], [])
        conn = self.ctx.db()
        statuses = {r[0] for r in conn.execute("SELECT status FROM replicas WHERE file_id=?", (fid,))}
        conn.close()
        self.assertEqual(statuses, {"to_remove"})

    def test_no_holder_online(self):
        _, h = self.user()
        self.three_providers()
        fid, _ = self.upload(h)
        conn = self.ctx.db()
        conn.execute("UPDATE files SET in_staging=0 WHERE id=?", (fid,))
        conn.commit()
        conn.close()
        r = self.client.get(f"/api/files/{fid}/blob", headers=h)
        self.assertEqual(r.status_code, 503)
        self.assertEqual(r.json()["error"]["code"], "NO_HOLDER_ONLINE")
        self.assertIn("next_online_sim", r.json())


class TestRelayTiming(unittest.IsolatedAsyncioTestCase):
    """CONTRACT-CHANGES #11, fixed 14 Dec 2026: a relayed request's deadline starts when the host can first see it
    (it fetched the body), so spot-checks waiting in line behind copies on a busy host don't fail; a host that sees
    the challenge and is slow still fails; a download gives up on a host that doesn't pick up within READ_PICKUP_S."""

    async def asyncSetUp(self):
        from coordinator import relay
        self.relay = relay
        self.hub = relay.RelayHub()
        self.pid = "a" * 32
        await self.hub.poll(self.pid, wait=0)  # the host is connected

    async def _host_takes(self):
        tasks = await self.hub.poll(self.pid, wait=1)
        self.assertEqual(len(tasks), 1)
        return tasks[0]["id"]

    async def test_waiting_in_line_does_not_count(self):
        call = asyncio.create_task(self.hub.call(self.pid, "POST", "/audit", body=b'{"leaves":[1]}', timeout=0.5))
        tid = await self._host_takes()
        await asyncio.sleep(2.6)  # busy with copies: longer than the 0.5 s deadline + 1.5 s grace
        self.assertFalse(call.done())
        self.assertIsNotNone(self.hub.body(self.pid, tid))  # now the host sees the leaves
        self.hub.resolve(self.pid, tid, 200, {}, b"ok")
        r = await call
        self.assertEqual(r.status_code, 200)

    async def test_slow_after_seeing_the_challenge_still_fails(self):
        call = asyncio.create_task(self.hub.call(self.pid, "POST", "/audit", body=b'{"leaves":[1]}', timeout=0.5))
        tid = await self._host_takes()
        self.hub.body(self.pid, tid)
        await asyncio.sleep(2.6)
        self.hub.resolve(self.pid, tid, 200, {}, b"late")
        with self.assertRaises(self.relay.RelayTimeout):
            await call

    async def test_no_work_for_a_closed_poll(self):
        """A killed host leaves its last poll open: it must not take work, and calls to it fail at once."""
        async def gone():
            return True
        t0 = time.monotonic()
        call = asyncio.create_task(self.hub.call(self.pid, "POST", "/audit", body=b"{}", timeout=0.5))
        await asyncio.sleep(0.05)
        self.assertEqual(await self.hub.poll(self.pid, wait=5, gone=gone), [])
        with self.assertRaises(self.relay.RelayTimeout):
            await call
        self.assertLess(time.monotonic() - t0, 2.0)
        self.assertFalse(self.hub.connected(self.pid))
        with self.assertRaises(self.relay.RelayUnavailable):
            await self.hub.call(self.pid, "GET", "/health", timeout=1.0)

    async def test_download_moves_on_from_a_host_that_does_not_pick_up(self):
        old = self.relay.READ_PICKUP_S
        self.relay.READ_PICKUP_S = 0.5
        try:
            t0 = time.monotonic()
            with self.assertRaises(self.relay.RelayTimeout):
                await self.hub.call(self.pid, "GET", "/replicas/" + "b" * 32, timeout=30.0)
            self.assertLess(time.monotonic() - t0, 2.0)
        finally:
            self.relay.READ_PICKUP_S = old


class TestAdminReinstate(Base):
    """coordinator/admin.py reinstate: lifts a suspension caused by the network (timeouts), never one with bad proofs."""

    def test_reinstate(self):
        from coordinator import admin
        provs = self.three_providers()
        a, b = provs[0]["provider_id"], provs[1]["provider_id"]
        conn = self.ctx.db()
        conn.execute("UPDATE providers SET state='suspended', reputation=0.11, audits_fail=33 WHERE id=?", (a,))
        conn.execute("UPDATE providers SET state='suspended', reputation=0.1, bad_proofs=2 WHERE id=?", (b,))
        conn.commit()
        conn.close()
        cfg = self.ctx.config
        self.assertEqual(admin.reinstate(cfg, "Lab-PC-A", "relay timeouts"), 0)
        self.assertEqual(admin.reinstate(cfg, "Lab-PC-A", "again"), 1)            # not suspended any more
        self.assertEqual(admin.reinstate(cfg, "Hostel-Laptop-B", "no"), 2)        # bad proofs: refused
        conn = self.ctx.db()
        ra = conn.execute("SELECT state, reputation, audits_fail FROM providers WHERE id=?", (a,)).fetchone()
        rb = conn.execute("SELECT state FROM providers WHERE id=?", (b,)).fetchone()
        ev = conn.execute("SELECT data_json FROM events WHERE type='provider.state' ORDER BY id DESC LIMIT 1").fetchone()
        conn.close()
        self.assertEqual((ra["state"], ra["reputation"], ra["audits_fail"]), ("active", 0.5, 33))
        self.assertEqual(rb["state"], "suspended")
        self.assertIn("reinstated by the owner: relay timeouts", ev["data_json"])


class TestShareLinks(Base):
    """CONTRACT-CHANGES #13: share links open one file without an account; the file key never reaches the server."""

    def test_share_open_revoke_delete(self):
        _, h1 = self.user("asha")
        _, h2 = self.user("bilal")
        self.three_providers()
        data = bz1(3000)
        fid, _ = self.upload(h1, data=data, name=b"locked-name")
        # only the owner can make a link
        self.assertEqual(self.client.post(f"/api/files/{fid}/share", headers=h2).status_code, 404)
        self.assertEqual(self.client.post(f"/api/files/{fid}/share").status_code, 401)
        r = self.client.post(f"/api/files/{fid}/share", headers=h1)
        self.assertEqual(r.status_code, 201, r.text)
        tok = r.json()["share_token"]
        self.assertGreaterEqual(len(tok), 24)
        # anyone with the token: info + blob, no account
        info = self.client.get(f"/api/share/{fid}?t={tok}").json()
        self.assertEqual(info["enc_name"], b64(b"locked-name"))
        self.assertEqual(info["size_cipher"], len(data))
        blob = self.client.get(f"/api/share/{fid}/blob?t={tok}")
        self.assertEqual(blob.status_code, 200)
        self.assertEqual(blob.content, data)
        # wrong or missing token, wrong file: all the same 404
        for url in (f"/api/share/{fid}?t=wrong-token-xxxxxxxx", f"/api/share/{fid}", f"/api/share/{'0' * 32}?t={tok}",
                    f"/api/share/{fid}/blob?t=x"):
            self.assertEqual(self.client.get(url).status_code, 404, url)
        # the server keeps only a hash of the token
        conn = self.ctx.db()
        stored = [r[0] for r in conn.execute("SELECT token_hash FROM shares")]
        conn.close()
        self.assertEqual(stored, [hashlib.sha256(tok.encode()).hexdigest()])
        # turning links off
        tok2 = self.client.post(f"/api/files/{fid}/share", headers=h1).json()["share_token"]
        self.assertEqual(self.client.delete(f"/api/files/{fid}/share", headers=h2).status_code, 404)
        self.assertEqual(self.client.delete(f"/api/files/{fid}/share", headers=h1).json()["revoked"], 2)
        self.assertEqual(self.client.get(f"/api/share/{fid}?t={tok2}").status_code, 404)
        # deleting the file ends its links
        tok3 = self.client.post(f"/api/files/{fid}/share", headers=h1).json()["share_token"]
        self.assertEqual(self.client.delete(f"/api/files/{fid}", headers=h1).status_code, 204)
        self.assertEqual(self.client.get(f"/api/share/{fid}/blob?t={tok3}").status_code, 404)


class TestFallbackDelivery(Base):
    """The real fallback integrity, with the hosts faked by an httpx MockTransport."""

    def setUp(self):
        super().setUp()
        self.ctx.mods.integrity = fallbacks.integrity
        self.store: dict[str, bytes] = {}

        def handler(req: httpx.Request):
            key = f"{req.url.port}{req.url.path}"
            if req.method == "PUT":
                self.store[key] = req.content
                return httpx.Response(201, json={"stored_bytes": len(req.content)})
            if req.method == "GET" and key in self.store:
                return httpx.Response(200, content=self.store[key])
            return httpx.Response(404)

        # The lifespan closes whatever ctx.http is at shutdown, so it will close this mock client.
        self.ctx.http = httpx.AsyncClient(transport=httpx.MockTransport(handler))

    def test_delivery_stores_three_and_clears_staging(self):
        _, h = self.user()
        provs = self.three_providers()
        data = bz1(5000)
        fid, r = self.upload(h, data=data)
        self.assertEqual(r.status_code, 201, r.text)
        info = r.json()
        self.assertEqual(info["status"], "stored")
        self.assertEqual(info["good_copies"], 3)
        self.assertEqual(len(self.store), 3)
        self.assertFalse((self.ctx.staging_dir / f"{fid}.bz1").exists())

        # Download needs an online holder: send one heartbeat.
        p = provs[0]
        hb = self.client.post(f"/api/providers/{p['provider_id']}/heartbeat", headers={"X-Provider-Token":
                              p["provider_token"]}, json={"used_bytes": 0, "capacity_bytes": 10**9,
                                                          "replica_ids": [fid], "scheduled_online": True})
        self.assertEqual(hb.status_code, 200)
        blob = self.client.get(f"/api/files/{fid}/blob", headers=h)
        self.assertEqual(blob.status_code, 200)
        self.assertEqual(blob.headers["X-Served-By"], p["provider_id"])
        self.assertEqual(blob.content, data)


class TestProviders(Base):
    def test_register_heartbeat_status_and_bad_token(self):
        p = self.provider("Lab-PC-A", "morning", 9001)
        self.assertEqual(p["state"], "vetting")
        self.assertEqual(p["schedule"]["windows"][0]["start"], "06:00")
        pid, tok = p["provider_id"], p["provider_token"]
        bad = self.client.post(f"/api/providers/{pid}/heartbeat", headers={"X-Provider-Token": "nope"}, json={})
        self.assertEqual(bad.status_code, 401)
        self.assertEqual(self.client.post(f"/api/providers/{'0' * 32}/heartbeat", json={}).status_code, 404)
        lst = self.client.get("/api/providers").json()["providers"]
        self.assertEqual(lst[0]["status"], "offline_expected")  # just registered: grace_s to send a heartbeat
        ok = self.client.post(f"/api/providers/{pid}/heartbeat", headers={"X-Provider-Token": tok},
                              json={"used_bytes": 5, "capacity_bytes": 10**9, "replica_ids": [],
                                    "scheduled_online": True})
        self.assertEqual(ok.status_code, 200)
        self.assertTrue(ok.json()["ok"])
        info = self.client.get("/api/providers").json()["providers"][0]
        self.assertEqual((info["status"], info["online_now"], info["used_bytes"]), ("online", True, 5))
        for k in ("provider_id", "name", "owner_name", "device_type", "url", "state", "status", "reputation",
                  "schedule", "schedule_label", "scheduled_now", "online_now", "used_bytes", "capacity_bytes",
                  "replicas", "audits_ok", "audits_fail", "earned_paise", "held_paise"):
            self.assertIn(k, info)

    def test_invalid_schedule_and_missing_fields(self):
        r = self.client.post("/api/providers/register", json={
            "name": "X", "owner_name": "Y", "device_type": "desktop", "url": "http://1.2.3.4:9001",
            "capacity_bytes": 10, "schedule": {"windows": [{"days": ["*"], "start": "09:00", "end": "09:00"}]}})
        self.assertEqual(r.status_code, 400)
        r = self.client.post("/api/providers/register", json={"name": "X"})
        self.assertEqual(r.status_code, 400)
        r = self.client.post("/api/providers/register", json={
            "name": "X", "owner_name": "Y", "device_type": "desktop", "url": "http://1.2.3.4:9001",
            "capacity_bytes": 10, "schedule_text": "weekdays 9 to 6"})
        self.assertEqual(r.status_code, 400)  # no AI module installed

    def test_graceful_exit(self):
        p = self.provider("Lab-PC-A", "morning", 9001)
        r = self.client.post(f"/api/providers/{p['provider_id']}/exit", headers={"X-Provider-Token":
                                                                                  p["provider_token"]})
        self.assertEqual(r.json(), {"ok": True})
        for _ in range(50):
            if self.client.get("/api/providers").json()["providers"][0]["state"] == "exited":
                break
            time.sleep(0.02)
        self.assertEqual(self.client.get("/api/providers").json()["providers"][0]["state"], "exited")


class TestHostAddress(Base):
    """CONTRACT-CHANGES #9: a host whose address changes (new Wi-Fi IP) tells the network in its heartbeat."""

    def beat(self, p, **body):
        return self.client.post(f"/api/providers/{p['provider_id']}/heartbeat",
                                headers={"X-Provider-Token": p["provider_token"]},
                                json={"used_bytes": 0, "capacity_bytes": 10**9, **body})

    def url_of(self, p):
        return next(x["url"] for x in self.client.get("/api/providers").json()["providers"]
                    if x["provider_id"] == p["provider_id"])

    def moves(self):
        return [e["data"] for e in self.ctx.bus.replay(0) if e["type"] == "provider.moved"]

    def test_heartbeat_moves_a_host_once(self):
        p = self.provider("Lab-PC-A", "morning", 9001)
        self.assertEqual(self.beat(p).json()["url"], "http://10.0.0.5:9001")        # no url: address kept
        r = self.beat(p, url="http://10.0.0.9:9001/")
        self.assertEqual((r.status_code, r.json()["url"]), (200, "http://10.0.0.9:9001"))
        self.assertEqual(self.url_of(p), "http://10.0.0.9:9001")
        self.assertEqual(self.beat(p, url="http://10.0.0.9:9001").status_code, 200)  # same address again
        self.assertEqual(self.moves(), [{"provider_id": p["provider_id"], "name": "Lab-PC-A",
                                         "url": "http://10.0.0.9:9001", "previous_url": "http://10.0.0.5:9001"}])

    def test_only_the_host_can_move_itself_and_only_to_a_plain_address(self):
        p = self.provider("Lab-PC-A", "morning", 9001)
        stolen = self.client.post(f"/api/providers/{p['provider_id']}/heartbeat", headers={"X-Provider-Token": "x"},
                                  json={"url": "http://10.0.0.66:9001"})
        self.assertEqual(stolen.status_code, 401)
        for bad in ("ftp://10.0.0.9:9001", "http://10.0.0.9", "http://u:p@10.0.0.9:9001", "http://10.0.0.9:9001/x",
                    "http://10.0.0.9:9001?a=1", "http://10.0.0.9:99999", "http://:9001", "", 42):
            r = self.beat(p, url=bad)
            self.assertEqual((r.status_code, r.json()["error"]["code"]), (400, "BAD_REQUEST"), bad)
        self.assertEqual(self.url_of(p), "http://10.0.0.5:9001")
        self.assertEqual(self.moves(), [])
        r = self.client.post("/api/providers/register", json={       # registration uses the same check
            "name": "X", "owner_name": "Y", "device_type": "desktop", "url": "http://1.2.3.4:9001/admin",
            "capacity_bytes": 10, "schedule": PRESETS["morning"]})
        self.assertEqual(r.status_code, 400)

    def test_owners_location_records_get_the_new_address(self):
        a, b, c = self.three_providers()
        _, h1 = self.user("asha")
        _, h2 = self.user("ravi")
        fid, r = self.upload(h1)
        self.assertEqual(r.status_code, 201)
        mark = self.client.get("/api/location-changes", headers=h1).json()["last_id"]
        self.beat(c, url="http://10.0.0.77:9003")
        got = self.client.get("/api/location-changes", params={"since": mark}, headers=h1).json()
        self.assertEqual([x["type"] for x in got["changes"]], ["provider.moved"])
        self.assertEqual(got["changes"][0]["data"]["url"], "http://10.0.0.77:9003")
        holders = {h["provider_id"]: h["url"] for h in got["files"][0]["holders"]}
        self.assertEqual(got["files"][0]["file_id"], fid)
        self.assertEqual(holders[c["provider_id"]], "http://10.0.0.77:9003")
        self.assertEqual(holders[a["provider_id"]], "http://10.0.0.5:9001")
        other = self.client.get("/api/location-changes", params={"since": mark}, headers=h2).json()
        self.assertEqual((other["changes"], other["files"]), ([], []))   # ravi has nothing on that host


class TestPrivacy(Base):
    """CONTRACT-CHANGES #8: what anyone on the LAN can learn about accounts without logging in."""

    def test_salt_doesnt_reveal_which_accounts_exist(self):
        real_salt = b64(os.urandom(16))
        r = self.client.post("/api/users/register", json={"name": "asha@example.com", "salt": real_salt,
                                                          "auth_key": b64(b"k" * 32)})
        self.assertEqual(r.status_code, 201)
        salt = lambda n: self.client.get("/api/users/salt", params={"name": n})
        self.assertEqual(salt("asha@example.com").json(), {"salt": real_salt})
        a, b, other = salt("nobody@example.com"), salt("nobody@example.com"), salt("someone@example.com")
        self.assertEqual((a.status_code, set(a.json())), (200, {"salt"}))          # same answer shape as a real one
        self.assertEqual(len(base64.b64decode(a.json()["salt"], validate=True)), 16)
        self.assertEqual(len(a.json()["salt"]), len(real_salt))
        self.assertEqual(a.json(), b.json())                                       # stable, like a real salt
        self.assertNotEqual(a.json(), other.json())
        restarted = create_app(load_config(), self.mods, start_loops=False)        # and stable across restarts
        with TestClient(restarted) as c2:
            self.assertEqual(c2.get("/api/users/salt", params={"name": "nobody@example.com"}).json(), a.json())
        self.assertEqual(salt("").status_code, 400)
        self.assertEqual(salt("x" * 65).status_code, 400)

    def test_login_gives_one_answer_for_unknown_names_and_wrong_passwords(self):
        self.user("asha@example.com")
        wrong = self.client.post("/api/users/login", json={"name": "asha@example.com", "auth_key": b64(b"x" * 32)})
        unknown = self.client.post("/api/users/login", json={"name": "nobody@example.com", "auth_key": b64(b"x" * 32)})
        self.assertEqual((wrong.status_code, unknown.status_code), (401, 401))
        self.assertEqual(wrong.json(), unknown.json())

    def test_public_views_and_events_show_account_names_masked(self):
        import ledger as real_ledger
        self.ctx.mods.ledger = real_ledger
        self.three_providers()
        _, ha = self.user("asha@example.com")
        _, hr = self.user("ravi")
        for h in (ha, hr):
            self.assertEqual(self.upload(h)[1].status_code, 201)
        net = self.client.get("/api/network")
        self.assertEqual(sorted(f["owner_name"] for f in net.json()["files"]), ["a***@example.com", "r***"])
        summ = self.client.get("/api/ledger/summary")
        self.assertEqual(sorted(u["name"] for u in summ.json()["users"]), ["a***@example.com", "r***"])
        real_ledger.on_sim_hour(self.ctx, self.ctx.clock.now().replace(minute=0, second=0, microsecond=0))
        memos = [e["data"]["memo"] for e in self.ctx.bus.replay(0)
                 if e["type"] == "ledger.entry" and e["data"].get("party") == "user"]
        self.assertEqual(len(memos), 2, memos)
        self.assertTrue(all(m.startswith(("a***@example.com: ", "r***: ")) for m in memos), memos)
        replayed = json.dumps(self.ctx.bus.replay(0))
        for text in (net.text, summ.text, replayed):
            self.assertNotIn("asha@example.com", text)
            self.assertNotIn('"ravi', text)
        self.assertEqual(self.client.get("/api/files", headers=ha).status_code, 200)   # owners still see their own files

    def test_names_in_events_stored_before_8_are_masked_once(self):
        uid, _ = self.user("asha@example.com")
        conn = self.ctx.db()
        try:
            def add(data):
                return conn.execute("INSERT INTO events(type, sim_time, real_time, data_json) VALUES "
                                    "('ledger.entry', '', '', ?)", (json.dumps(data),)).lastrowid
            old = add({"party": "user", "party_id": uid, "kind": "charge", "amount_paise": 1.5,
                       "memo": "asha@example.com: 1.00 MB stored (demo scale ×1000)"})
            host = add({"party": "provider", "party_id": "p1", "kind": "earn", "amount_paise": 0.5,
                        "memo": "Lab-PC-A: 1.00 MB kept (online)"})
            conn.execute("DELETE FROM coordinator_meta WHERE key='event_names_masked'")   # as before #8
            conn.commit()
        finally:
            conn.close()
        dbmod.init_db(self.ctx.db_path)
        conn = self.ctx.db()
        try:
            memo = lambda i: json.loads(conn.execute("SELECT data_json FROM events WHERE id=?", (i,))
                                        .fetchone()[0])["memo"]
            self.assertEqual(memo(old), "a***@example.com: 1.00 MB stored (demo scale ×1000)")
            self.assertEqual(memo(host), "Lab-PC-A: 1.00 MB kept (online)")
            self.assertEqual(json.loads(conn.execute("SELECT data_json FROM events WHERE id=?", (old,)).fetchone()[0])
                             ["amount_paise"], 1.5)
            self.assertIsNotNone(conn.execute("SELECT 1 FROM coordinator_meta WHERE key='event_names_masked'")
                                 .fetchone())
        finally:
            conn.close()


class TestSystem(Base):
    speed = 3600

    def test_clock_runs_and_can_jump(self):
        from shared.clock import parse_iso
        a = parse_iso(self.client.get("/api/clock").json()["sim_now"])
        time.sleep(0.4)
        snap = self.client.get("/api/clock").json()
        b = parse_iso(snap["sim_now"])
        self.assertEqual(snap["speed"], 3600)
        self.assertTrue(600 <= (b - a).total_seconds() <= 4000, (b - a))
        self.assertTrue(snap["sim_now"].endswith("+05:30"))
        self.assertTrue(snap["real_now"].endswith("Z"))
        self.client.post("/api/clock", json={"paused": True})
        c = parse_iso(self.client.get("/api/clock").json()["sim_now"])
        d = parse_iso(self.client.post("/api/clock", json={"advance_sim_minutes": 120}).json()["sim_now"])
        self.assertEqual((d - c).total_seconds(), 7200)
        self.assertEqual(self.client.post("/api/clock", json={"speed": -1}).status_code, 400)

    def test_presets_network_ledger_ai(self):
        presets = self.client.get("/api/presets").json()
        self.assertTrue({"always", "morning", "evening", "night", "office", "student", "lab"} <= set(presets))
        net = self.client.get("/api/network").json()
        self.assertEqual(set(net), {"clock", "providers", "files", "counters"})
        self.assertEqual(set(net["counters"]), {"devices", "bytes_offered", "bytes_stored", "files",
                                                "audits_passed", "audits_failed", "repairs_done",
                                                "earned_paise", "billed_paise", "saved_vs_google_paise"})
        self.assertIn("platform", self.client.get("/api/ledger/summary").json())
        self.assertEqual(self.client.get("/api/ledger/quote", params={"gb": 1200}).status_code, 200)
        self.assertEqual(self.client.get("/api/ledger/quote", params={"gb": "x"}).status_code, 400)
        r = self.client.post("/api/ai/parse-schedule", json={"text": "9 to 5"})
        self.assertEqual((r.status_code, r.json()["error"]["code"]), (501, "NOT_IMPLEMENTED"))
        self.assertEqual(self.client.get("/api/receipt-key").status_code, 501)
        self.assertEqual(self.client.post(f"/api/demo/providers/{'0' * 32}/offline").status_code, 404)
        self.assertEqual(self.client.get("/api/nope").json()["error"]["code"], "NOT_FOUND")

    def test_sse_replays_with_ids(self):
        self.ctx.emit("file.status", {"file_id": "a" * 32, "status": "stored"})
        self.ctx.emit("repair.done", {"file_id": "a" * 32, "new_provider_id": "b" * 32})

        async def collect(last_id=None):
            calls = {"n": 0}

            async def disconnected():
                calls["n"] += 1
                return True  # stop right after the replay

            return [chunk async for chunk in self.ctx.bus.stream(last_id, disconnected)]

        chunks = asyncio.run(collect())
        self.assertEqual(len(chunks), 2)
        self.assertTrue(chunks[0].startswith("id: 1\nevent: file.status\ndata: "))
        payload = json.loads(chunks[1].split("data: ", 1)[1])
        self.assertEqual(payload["type"], "repair.done")
        self.assertEqual(set(payload), {"type", "sim_time", "real_time", "data"})
        resumed = asyncio.run(collect(last_id=1))  # Last-Event-ID
        self.assertEqual(len(resumed), 1)
        self.assertTrue(resumed[0].startswith("id: 2\n"))


class TestDemoMode(Base):
    demo = False

    def test_demo_only_routes(self):
        r = self.client.post("/api/clock", json={"advance_sim_minutes": 60})
        self.assertEqual((r.status_code, r.json()["error"]["code"]), (409, "NOT_DEMO_MODE"))
        self.assertEqual(self.client.get("/api/clock").json()["speed"], 1)

    def test_clock_tells_hosts_the_mode(self):
        """CONTRACT-CHANGES #10 (I1): hosts read demo_mode from GET /api/clock."""
        self.assertIs(self.client.get("/api/clock").json()["demo_mode"], False)
        self.ctx.config["demo_mode"] = True
        self.assertIs(self.client.get("/api/clock").json()["demo_mode"], True)


class TestAuthLimits(Base):
    """CONTRACT-CHANGES #10 (I2): login and sign-up limits."""

    def login(self, name, key=b"k" * 32):
        return self.client.post("/api/users/login", json={"name": name, "auth_key": b64(key)})

    def limits(self, **kw):
        self.ctx.config["auth_limits"].update(kw)

    def later(self, seconds):
        lim = self.ctx.auth_limits
        t = lim.now() + seconds
        lim.now = lambda: t

    def code(self, r):
        return r.status_code, r.json()["error"]["code"] if r.status_code >= 400 else None

    def test_wrong_passwords_lock_that_name_then_it_frees(self):
        self.limits(login_fails_per_source=1000)
        self.user("asha")
        self.user("bob")
        for _ in range(10):
            self.assertEqual(self.code(self.login("asha", b"x" * 32)), (401, "UNAUTHORIZED"))
        r = self.login("asha", b"x" * 32)
        self.assertEqual(self.code(r), (429, "RATE_LIMITED"))
        self.assertTrue(0 < r.json()["retry_after_s"] <= 15 * 60 + 1)
        self.assertEqual(self.code(self.login("asha")), (429, "RATE_LIMITED"))     # even the right password
        self.assertEqual(self.login("bob").status_code, 200)                      # other accounts unaffected
        self.later(15 * 60 + 2)
        self.assertEqual(self.login("asha").status_code, 200)

    def test_unknown_names_are_limited_exactly_like_real_ones(self):
        self.limits(login_fails_per_source=1000)
        self.user("asha")
        answers = {}
        for name in ("asha", "nobody"):
            for _ in range(10):
                self.login(name, b"x" * 32)
            r = self.login(name, b"x" * 32)
            answers[name] = (r.status_code, r.json()["error"])
        self.assertEqual(answers["asha"], answers["nobody"])
        self.assertEqual(answers["asha"][0], 429)

    def test_a_good_login_clears_that_names_failures(self):
        self.limits(login_fails_per_source=1000)
        self.user("asha")
        for _ in range(9):
            self.login("asha", b"x" * 32)
        self.assertEqual(self.login("asha").status_code, 200)
        for _ in range(9):
            self.assertEqual(self.login("asha", b"x" * 32).status_code, 401)

    def test_wrong_passwords_from_one_device_lock_that_device(self):
        self.limits(login_fails_per_name=1000)
        self.user("asha")
        for i in range(10):
            self.assertEqual(self.login(f"guess{i}", b"x" * 32).status_code, 401)
        r = self.login("asha")
        self.assertEqual(self.code(r), (429, "RATE_LIMITED"))
        self.assertIn("device", r.json()["error"]["message"])

    def test_sign_ups_per_device_per_hour(self):
        for i in range(10):
            self.user(f"u{i}")
        r = self.client.post("/api/users/register", json={"name": "u10", "salt": b64(b"s" * 16),
                                                          "auth_key": b64(b"k" * 32)})
        self.assertEqual(self.code(r), (429, "RATE_LIMITED"))
        self.assertGreater(r.json()["retry_after_s"], 0)
        self.later(3601)
        self.user("u10")

    def test_zero_turns_limits_off(self):
        self.limits(login_fails_per_name=0, login_fails_per_source=0, signups_per_source_per_hour=0)
        for i in range(25):
            self.user(f"u{i}")
            self.assertEqual(self.login("u0", b"x" * 32).status_code, 401)
        self.assertEqual(self.login("u0").status_code, 200)


class TestNetworkKey(Base):
    """CONTRACT-CHANGES #10 (I3): with env BZ_NETWORK_KEY set, adding a host needs X-Network-Key."""
    KEY = "test-network-key-0123456789abcdef"

    def setUp(self):
        self._old_key = os.environ.get("BZ_NETWORK_KEY")
        os.environ["BZ_NETWORK_KEY"] = self.KEY
        super().setUp()

    def tearDown(self):
        super().tearDown()
        if self._old_key is None:
            os.environ.pop("BZ_NETWORK_KEY", None)
        else:
            os.environ["BZ_NETWORK_KEY"] = self._old_key

    def reg(self, headers=None, **over):
        body = {"name": "Oracle-Host-1", "owner_name": "Ravi", "device_type": "server",
                "url": "http://10.0.0.11:9001", "capacity_bytes": 10**9, "schedule": PRESETS["morning"], **over}
        return self.client.post("/api/providers/register", json=body, headers=headers or {})

    def test_register_needs_the_key(self):
        for h in ({}, {"X-Network-Key": "wrong"}, {"X-Network-Key": self.KEY[:-1]}, {"X-Network-Key": ""}):
            r = self.reg(h)
            self.assertEqual((r.status_code, r.json()["error"]["code"]), (403, "BAD_NETWORK_KEY"), h)
        # a stranger learns nothing else: even a broken body gets the same 403, not a 400
        r = self.client.post("/api/providers/register", json={"name": "x"})
        self.assertEqual(r.status_code, 403)
        self.assertEqual(self.client.get("/api/providers").json()["providers"], [])
        r = self.reg({"X-Network-Key": self.KEY})
        self.assertEqual(r.status_code, 201, r.text)
        # the key is only for adding a host: the host's own calls use its token, as before
        pid, tok = r.json()["provider_id"], r.json()["provider_token"]
        beat = {"used_bytes": 0, "capacity_bytes": 10**9, "replica_ids": [], "scheduled_online": True}
        self.assertEqual(self.client.post(f"/api/providers/{pid}/heartbeat", json=beat,
                                          headers={"X-Provider-Token": tok}).status_code, 200)

    def test_no_key_set_changes_nothing(self):
        os.environ.pop("BZ_NETWORK_KEY", None)
        self.assertEqual(self.reg().status_code, 201)


class TestLocationChanges(Base):
    """CONTRACT-CHANGES #2."""

    def test_changes_since(self):
        _, h1 = self.user("asha")
        _, h2 = self.user("bilal")
        self.three_providers()
        fid, _ = self.upload(h1)

        first = self.client.get("/api/location-changes", headers=h1).json()
        self.assertEqual((first["changes"], first["files"], first["more"]), ([], [], False))
        mark = first["last_id"]
        self.assertGreater(mark, 0)

        self.ctx.emit("repair.done", {"file_id": fid, "new_provider_id": "c" * 32, "coverage": {"c1": 1.0}})
        self.ctx.emit("clock.tick", {"sim_hour": "x"})  # not a location change

        got = self.client.get("/api/location-changes", params={"since": mark}, headers=h1).json()
        self.assertEqual([c["type"] for c in got["changes"]], ["repair.done"])
        self.assertEqual(got["changes"][0]["data"]["file_id"], fid)
        self.assertEqual([f["file_id"] for f in got["files"]], [fid])
        self.assertIn("url", got["files"][0]["holders"][0])
        self.assertGreater(got["last_id"], mark)

        other = self.client.get("/api/location-changes", params={"since": mark}, headers=h2).json()
        self.assertEqual(other["changes"], [])

        again = self.client.get("/api/location-changes", params={"since": got["last_id"]}, headers=h1).json()
        self.assertEqual(again["changes"], [])
        self.assertEqual(self.client.get("/api/location-changes", params={"since": 0}).status_code, 401)
        self.assertEqual(self.client.get("/api/location-changes", params={"since": "x"}, headers=h1).status_code,
                         400)


class TestLoops(Base):
    speed = 360
    loops = True

    def test_clock_tick_emitted_when_hour_crossed(self):
        self.client.post("/api/clock", json={"advance_sim_minutes": 125})
        for _ in range(40):
            conn = self.ctx.db()
            n = conn.execute("SELECT COUNT(*) FROM events WHERE type='clock.tick'").fetchone()[0]
            conn.close()
            if n >= 2:
                break
            time.sleep(0.1)
        self.assertGreaterEqual(n, 2)


class TestMerkleFallback(unittest.TestCase):
    """CONTRACT §12 test vectors against the fallback copy."""

    def test_vectors(self):
        m = fallbacks.merkle
        self.assertEqual(m.merkle_root(b"backslash zero"),
                         ("a3b8e31de1d1a2994ad32fd1e09d5a106806cc01c1f948ff43d3edba755d3fde", 1))
        d3 = bytes(i % 251 for i in range(2600))
        self.assertEqual(m.merkle_root(d3),
                         ("d0acec7643d037994dc83798d44f8b65a6ae114d0282195a188ed9b3801b935a", 3))
        d5 = bytes(i % 7 for i in range(4097))
        self.assertEqual(m.merkle_root(d5),
                         ("df8468ffe9cf36c2821e3fbe62af3ab6c3a42b15ab04b7209a2c650238c9ddc6", 5))
        leaves = m.leaf_hashes(d3)
        self.assertEqual(m.merkle_proof(leaves, 0), [
            ["R", "c6e702d49ba0529906bb6348c03dc1238404529f90d001ffe7c3addbf54ccd81"],
            ["R", "97f90089589e41cc44f2fc4745185b08ea004e2248cb0a35bc9aa97aaa1c499d"]])
        self.assertEqual(m.merkle_proof(leaves, 2),
                         [["L", "99007acf42ce9d9396e48147c28256b05bfa2c8f8a4f331415ecec7eb42e36ff"]])
        self.assertEqual(m.merkle_proof(m.leaf_hashes(d5), 4),
                         [["L", "79934e6b63406a89afc1046f2a7c7ca26fa7db30245ad73072ddc98066a952bd"]])
        root = m.merkle_root(d3)[0]
        self.assertTrue(m.verify_proof(root, 2, d3[2048:], m.merkle_proof(leaves, 2)))
        self.assertFalse(m.verify_proof(root, 2, b"tampered", m.merkle_proof(leaves, 2)))


class TestAccessLog(unittest.TestCase):
    def test_account_names_never_reach_the_access_log(self):
        import logging

        from coordinator.__main__ import HideAccountNames
        rec = logging.LogRecord("uvicorn.access", logging.INFO, "", 0, '%s - "%s %s HTTP/%s" %d',
                                ("10.0.0.5:5000", "GET", "/api/users/salt?name=asha%40example.com", "1.1", 200), None)
        HideAccountNames().filter(rec)
        self.assertNotIn("example.com", rec.getMessage())
        self.assertIn("/api/users/salt?name=<hidden>", rec.getMessage())

    def test_share_tokens_never_reach_the_access_log(self):
        import logging

        from coordinator.__main__ import HideAccountNames
        rec = logging.LogRecord("uvicorn.access", logging.INFO, "", 0, '%s - "%s %s HTTP/%s" %d',
                                ("10.0.0.5:5000", "GET", "/api/share/" + "a" * 32 + "/blob?t=SECRETtoken_123", "1.1", 200),
                                None)
        HideAccountNames().filter(rec)
        self.assertNotIn("SECRETtoken", rec.getMessage())
        self.assertIn("/blob?t=<hidden>", rec.getMessage())


# ---------------------------------------------------------------- email verification (CONTRACT-CHANGES #7)

sys.path.append(str(ROOT / "tests"))
from smtp_sink import SmtpSink, server_tls  # noqa: E402

from coordinator import email_verify  # noqa: E402


class _Capture(logging.Handler):
    """Every log line the coordinator writes during a test, tracebacks included."""

    def __init__(self):
        super().__init__(logging.DEBUG)
        self.lines: list[str] = []

    def emit(self, record):
        self.lines.append(logging.Formatter("%(name)s %(message)s").format(record))


class EmailBase(Base):
    """Email verification on, sent to a local test mail server (plain SMTP, no login). Time is controlled."""

    def setUp(self):
        self._env = {k: os.environ.pop(k, None) for k in ("BZ_SMTP_USER", "BZ_SMTP_PASSWORD")}
        self.sink = SmtpSink().start()
        self.extra_cfg = {"email": {"enabled": True, "smtp_host": "127.0.0.1", "smtp_port": self.sink.port,
                                    "security": "none", "from": "AROM test <arom@example.com>", "timeout_s": 5}}
        self.t = datetime.now(timezone.utc)
        self._real_now = email_verify._now
        email_verify._now = lambda: self.t
        self.logs = _Capture()
        logging.getLogger().addHandler(self.logs)
        self._level = logging.getLogger().level
        logging.getLogger().setLevel(logging.DEBUG)
        super().setUp()

    def tearDown(self):
        super().tearDown()
        logging.getLogger().removeHandler(self.logs)
        logging.getLogger().setLevel(self._level)
        email_verify._now = self._real_now
        self.sink.stop()
        for k, v in self._env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    def later(self, seconds: float) -> None:
        self.t += timedelta(seconds=seconds)

    def start(self, h, email, **headers):
        return self.client.post("/api/users/email/start", json={"email": email}, headers={**h, **headers})

    def verify(self, h, code):
        return self.client.post("/api/users/email/verify", json={"code": code}, headers=h)

    def me(self, h) -> dict:
        r = self.client.get("/api/users/me", headers=h)
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def err(self, r) -> tuple[int, str]:
        return r.status_code, r.json()["error"]["code"]


class TestEmailVerification(EmailBase):
    def test_code_arrives_and_verifies_exactly_once(self):
        self.assertTrue(self.ctx.config["demo_mode"])   # demo mode is no way around verification
        self.three_providers()
        _, h = self.user("new@example.com")
        me = self.me(h)
        self.assertEqual((me["email_verified"], me["email_required"], me["email_service"], me["email_hint"]),
                         (False, True, True, None))
        self.assertEqual(self.err(self.upload(h)[1]), (403, "EMAIL_NOT_VERIFIED"))

        r = self.start(h, "  New@Example.COM ", host="evil.example:666")   # a poisoned Host header
        self.assertEqual(r.status_code, 202, r.text)
        self.assertEqual(r.json(), {"resend_after_s": 60, "expires_in_s": 1800})
        [mail] = self.sink.to("new@example.com")
        code = mail.code
        self.assertRegex(code, r"^[A-Z2-9]{10}$")
        self.assertNotIn("evil", mail.raw.decode("utf-8", "replace"))
        self.assertNotIn("http", mail.body.lower())   # no link at all, so there is nothing to poison
        conn = self.ctx.db()
        hashes = [r["token_hash"] for r in conn.execute("SELECT token_hash FROM email_tokens")]
        conn.close()
        self.assertEqual(hashes, [hashlib.sha256(code.encode()).hexdigest()])   # only the hash is stored
        stored = b"".join(p.read_bytes() for p in self.ctx.data_dir.glob("coordinator.db*"))
        self.assertNotIn(code.encode(), stored)

        r = self.verify(h, f" {code[:5].lower()} - {code[5:]} ")   # spaces, a dash and small letters are fine
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json(), {"email_verified": True, "email_hint": "n***@example.com"})
        self.assertEqual(self.err(self.verify(h, code)), (400, "BAD_CODE"))   # works once
        me = self.me(h)
        self.assertEqual((me["email_verified"], me["email_hint"]), (True, "n***@example.com"))
        self.assertEqual(self.upload(h)[1].status_code, 201)

    def test_replaced_and_malformed_codes_fail(self):
        _, h = self.user("a@example.com")
        self.assertEqual(self.start(h, "a@example.com").status_code, 202)
        first = self.sink.last_code()
        self.later(61)
        self.assertEqual(self.start(h, "a@example.com").status_code, 202)
        second = self.sink.last_code()
        self.assertNotEqual(first, second)
        for bad in (first, "ABCDE", None):   # replaced, too short, missing
            self.assertEqual(self.err(self.verify(h, bad)), (400, "BAD_CODE"), bad)
        self.assertEqual(self.verify(h, second).status_code, 200)

    def test_expired_code_fails(self):
        _, h = self.user("a@example.com")
        self.start(h, "a@example.com")
        code = self.sink.last_code()
        self.later(30 * 60 + 1)
        self.assertEqual(self.err(self.verify(h, code)), (400, "BAD_CODE"))
        self.assertFalse(self.me(h)["email_verified"])

    def test_five_wrong_tries_end_a_code(self):
        _, h = self.user("a@example.com")
        self.start(h, "a@example.com")
        code = self.sink.last_code()
        wrong = "".join("B" if ch == "A" else "A" for ch in code)
        for _ in range(5):
            self.assertEqual(self.err(self.verify(h, wrong)), (400, "BAD_CODE"))
        self.assertEqual(self.err(self.verify(h, code)), (400, "BAD_CODE"))   # the right code is dead now
        self.later(61)
        self.start(h, "a@example.com")
        self.assertEqual(self.verify(h, self.sink.last_code()).status_code, 200)

    def test_resend_cooldown_and_hourly_limit(self):
        _, h = self.user("a@example.com")
        self.assertEqual(self.start(h, "a@example.com").status_code, 202)
        r = self.start(h, "a@example.com")
        self.assertEqual(self.err(r), (429, "RATE_LIMITED"))
        self.assertTrue(55 <= r.json()["retry_after_s"] <= 61, r.json())
        for _ in range(4):   # 5 per account per hour
            self.later(61)
            self.assertEqual(self.start(h, "a@example.com").status_code, 202)
        self.later(61)
        r = self.start(h, "a@example.com")
        self.assertEqual(self.err(r), (429, "RATE_LIMITED"))
        self.assertGreater(r.json()["retry_after_s"], 61)   # the hourly limit this time, not the cooldown
        self.assertEqual(len(self.sink.messages), 5)          # nothing was sent while refused
        self.later(3600)
        self.assertEqual(self.start(h, "a@example.com").status_code, 202)

    def test_limits_per_device_and_on_tries(self):
        self.ctx.config["email"].update(sends_per_source_per_hour=3, verify_tries_per_account_per_hour=4)
        hs = [self.user(f"u{i}@example.com")[1] for i in range(4)]
        for i, h in enumerate(hs[:3]):
            self.assertEqual(self.start(h, f"u{i}@example.com").status_code, 202)
        self.assertEqual(self.err(self.start(hs[3], "u3@example.com")), (429, "RATE_LIMITED"))   # same device
        for _ in range(4):
            self.assertEqual(self.verify(hs[0], "ZZZZZZZZZZ").status_code, 400)
        self.assertEqual(self.err(self.verify(hs[0], self.sink.last_code("u0@example.com"))), (429, "RATE_LIMITED"))

    def test_taken_address_gets_the_same_answer_and_its_owner_a_warning(self):
        _, owner = self.user("owner@example.com")
        self.start(owner, "owner@example.com")
        self.assertEqual(self.verify(owner, self.sink.last_code()).status_code, 200)
        _, other = self.user("other")
        _, third = self.user("third")
        taken, free = self.start(other, "Owner@example.com"), self.start(third, "free@example.com")
        self.assertEqual((taken.status_code, taken.json()), (free.status_code, free.json()))
        warning = self.sink.to("owner@example.com")[-1]
        self.assertIn("Someone tried", warning.subject)
        self.assertIsNone(warning.code)
        self.assertEqual(self.err(self.verify(other, "ABCDEFGHJK")), (400, "BAD_CODE"))
        self.assertFalse(self.me(other)["email_verified"])

    def test_two_accounts_waiting_on_one_address(self):
        _, a = self.user("a")
        _, b = self.user("b")
        self.start(a, "shared@example.com")
        code_a = self.sink.last_code()
        self.start(b, "shared@example.com")
        code_b = self.sink.last_code()
        self.assertEqual(self.verify(a, code_a).status_code, 200)
        # Only the holder of a code sent to that inbox can see this.
        self.assertEqual(self.err(self.verify(b, code_b)), (409, "EXISTS"))
        self.assertFalse(self.me(b)["email_verified"])

    def test_no_mail_server_never_verifies(self):
        _, h = self.user("a@example.com")
        self.sink.stop()
        r = self.start(h, "a@example.com")
        self.assertEqual(self.err(r), (503, "EMAIL_UNAVAILABLE"))
        self.assertIn("couldn't be reached", r.json()["error"]["message"])
        conn = self.ctx.db()
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM email_tokens").fetchone()[0], 0)
        conn.close()
        me = self.me(h)
        self.assertEqual((me["email_verified"], me["email_required"]), (False, True))
        self.assertEqual(self.err(self.upload(h)[1]), (403, "EMAIL_NOT_VERIFIED"))
        self.ctx.config["email"]["smtp_host"] = ""
        self.later(61)
        r = self.start(h, "a@example.com")
        self.assertEqual(self.err(r), (503, "EMAIL_UNAVAILABLE"))
        self.assertIn("isn't set up", r.json()["error"]["message"])
        self.assertFalse(self.me(h)["email_service"])

    def test_mail_login_never_goes_over_plain_smtp(self):
        os.environ["BZ_SMTP_PASSWORD"] = "pw-never-in-clear"
        _, h = self.user("a@example.com")
        r = self.start(h, "a@example.com")
        self.assertEqual(self.err(r), (503, "EMAIL_UNAVAILABLE"))
        self.assertIn("plain SMTP", r.json()["error"]["message"])
        self.assertEqual(self.sink.messages, [])

    def test_plain_smtp_only_to_this_computer(self):
        _, h = self.user("a@example.com")
        for host in ("192.168.1.20", "mail.example.com", "10.0.0.5"):
            self.ctx.config["email"]["smtp_host"] = host
            r = self.start(h, "a@example.com")
            self.assertEqual(self.err(r), (503, "EMAIL_UNAVAILABLE"), host)
            self.assertIn("unencrypted", r.json()["error"]["message"])
            self.assertFalse(self.me(h)["email_service"])
        for host in ("localhost", "127.0.0.1", "::1", "[::1]"):
            self.assertTrue(email_verify._on_this_computer(host), host)
        self.assertEqual(self.sink.messages, [])

    def test_older_accounts_keep_working_and_verified_ones_need_no_mail_server(self):
        self.three_providers()
        self.ctx.config["email"]["enabled"] = False
        _, old = self.user("old@example.com")   # made before verification was turned on
        self.ctx.config["email"]["enabled"] = True
        me = self.me(old)
        self.assertEqual((me["email_verified"], me["email_required"]), (False, False))
        self.assertEqual(self.upload(old)[1].status_code, 201)

        _, new = self.user("new@example.com")
        self.start(new, "new@example.com")
        self.assertEqual(self.verify(new, self.sink.last_code()).status_code, 200)
        self.sink.stop()   # the mail server (or the internet) is gone
        ok = self.client.post("/api/users/login", json={"name": "new@example.com", "auth_key": b64(b"k" * 32)})
        self.assertEqual(ok.status_code, 200)
        h = {"Authorization": f"Bearer {ok.json()['token']}"}
        self.assertTrue(self.me(h)["email_verified"])
        fid, r = self.upload(h)
        self.assertEqual(r.status_code, 201, r.text)
        self.assertEqual(self.client.get(f"/api/files/{fid}/blob", headers=h).status_code, 200)

    def test_nothing_secret_reaches_the_logs(self):
        _, h = self.user("private.person@example.com")
        self.start(h, "private.person@example.com")
        code = self.sink.last_code()
        self.verify(h, "ABCDEFGHJK")
        self.verify(h, code)
        self.sink.stop()
        self.later(61)
        self.start(h, "private.person@example.com")   # fails: logged as a warning
        text = "\n".join(self.logs.lines)
        self.assertIn("verification email not sent", text)   # the failure is logged...
        for secret in ("private.person", "example.com", code, f"{code[:5]}-{code[5:]}"):
            self.assertNotIn(secret, text)                    # ...without the address or the code


class TestEmailTls(EmailBase):
    """STARTTLS and TLS with real certificate checks, using a self-signed certificate from the launcher."""

    def setUp(self):
        super().setUp()
        from launcher.main import make_cert
        self.cert, key = make_cert(pathlib.Path(self.tmp) / "tls", "127.0.0.1")
        self.tls = server_tls(self.cert, key)

    def use(self, sink: SmtpSink, **email) -> None:
        self.sink.stop()
        self.sink = sink.start()
        self.ctx.config["email"].update(smtp_port=sink.port, **email)

    def test_no_starttls_offered_is_refused_not_downgraded(self):
        self.use(SmtpSink(), security="starttls")
        _, h = self.user("a@example.com")
        r = self.start(h, "a@example.com")
        self.assertEqual(self.err(r), (503, "EMAIL_UNAVAILABLE"))
        self.assertIn("STARTTLS", r.json()["error"]["message"])
        self.assertEqual(self.sink.messages, [])

    def test_untrusted_certificate_is_refused(self):
        self.use(SmtpSink(starttls_context=self.tls), security="starttls")
        _, h = self.user("a@example.com")
        r = self.start(h, "a@example.com")
        self.assertEqual(self.err(r), (503, "EMAIL_UNAVAILABLE"))
        self.assertIn("certificate", r.json()["error"]["message"])
        self.assertEqual(self.sink.messages, [])

    def test_starttls_and_tls_with_a_login_and_no_secrets_in_logs(self):
        os.environ["BZ_SMTP_USER"], os.environ["BZ_SMTP_PASSWORD"] = "relay-user-x1", "relay-pass-y2"
        codes = []
        for i, (kw, security) in enumerate((({"starttls_context": self.tls}, "starttls"),
                                            ({"tls_context": self.tls}, "tls"))):
            self.use(SmtpSink(auth=("relay-user-x1", "relay-pass-y2"), **kw), security=security, ca_file=str(self.cert))
            _, h = self.user(f"tls{i}@example.com")
            self.assertEqual(self.start(h, f"tls{i}@example.com").status_code, 202)
            [mail] = self.sink.messages
            self.assertTrue(mail.tls)
            self.assertEqual(self.sink.logins, [("relay-user-x1", "relay-pass-y2")])
            codes.append(mail.code)
            self.assertEqual(self.verify(h, mail.code).status_code, 200)
        self.use(SmtpSink(starttls_context=self.tls, auth=("relay-user-x1", "another")), security="starttls",
                 ca_file=str(self.cert))
        _, h = self.user("tls-wrong@example.com")
        r = self.start(h, "tls-wrong@example.com")
        self.assertEqual(self.err(r), (503, "EMAIL_UNAVAILABLE"))
        self.assertIn("username or password", r.json()["error"]["message"])
        text = "\n".join(self.logs.lines)
        self.assertIn("verification email not sent", text)
        for secret in ("relay-user-x1", "relay-pass-y2", "example.com", *codes):
            self.assertNotIn(secret, text)


class TestEmailOff(Base):
    """email.enabled false, the default: nobody is asked to verify and nothing is sent."""

    def test_off_by_default(self):
        self.three_providers()
        _, h = self.user("a@example.com")
        me = self.client.get("/api/users/me", headers=h).json()
        self.assertEqual((me["name"], me["email_verified"], me["email_required"], me["email_service"]),
                         ("a@example.com", False, False, False))
        self.assertEqual(self.upload(h)[1].status_code, 201)
        for path, body in (("start", {"email": "a@example.com"}), ("verify", {"code": "ABCDEFGHJK"})):
            r = self.client.post(f"/api/users/email/{path}", json=body, headers=h)
            self.assertEqual((r.status_code, r.json()["error"]["code"]), (503, "EMAIL_UNAVAILABLE"))
        conn = self.ctx.db()
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM email_addr").fetchone()[0], 0)
        conn.close()
        self.assertEqual(self.client.get("/api/users/me").status_code, 401)
        self.assertEqual(self.client.post("/api/users/email/start", json={"email": "a@example.com"}).status_code, 401)


class TestEmailHelpers(unittest.TestCase):
    def test_addresses(self):
        n = email_verify.normalize_email
        self.assertEqual(n("  Asha.K+arom@Mail.Example.COM "), "asha.k+arom@mail.example.com")
        for bad in ("", "a", "a@b", "a@@b.com", "a b@c.com", "a@b.com\r\nBcc: x@example.com", ".a@b.com", "a.@b.com",
                    "a..b@c.com", "a@-b.com", "a@b-.com", "a@1.2.3.4", "é@b.com", "x" * 65 + "@b.com", None, 5):
            self.assertIsNone(n(bad), bad)
        self.assertEqual(email_verify.hint("asha@example.com"), "a***@example.com")

    def test_codes(self):
        self.assertEqual(len(set(email_verify.ALPHABET)), 32)   # 10 characters = 50 bits
        c = email_verify.new_code()
        self.assertEqual(len(c), 10)
        self.assertLessEqual(set(c), set(email_verify.ALPHABET))
        self.assertEqual(email_verify.clean_code(f" {c[:5].lower()}-{c[5:]} "), c)
        for bad in ("O0O0O0O0O0", "ABCDE", "ABCDEFGHJK2", None, 7):
            self.assertIsNone(email_verify.clean_code(bad), bad)


if __name__ == "__main__":
    unittest.main()
