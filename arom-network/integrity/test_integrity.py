"""Module 03 tests against fake hosts (tiny http.server threads speaking CONTRACT §9).

python -m unittest discover -s integrity -p "test_*.py"
"""
from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import os
import pathlib
import shutil
import sys
import tempfile
import threading
import unittest
import uuid
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import httpx  # noqa: E402
from cryptography.hazmat.primitives.asymmetric import ec  # noqa: E402

import integrity  # noqa: E402
import placement  # noqa: E402
from coordinator import fallbacks  # noqa: E402
from coordinator.context import CoordinatorContext  # noqa: E402
from coordinator.modules import Modules  # noqa: E402
from integrity import receipts  # noqa: E402
from shared import merkle  # noqa: E402
from shared.clock import IST, SimClock, iso_real  # noqa: E402
from shared.config import DEFAULTS  # noqa: E402

PRESETS = json.loads((ROOT / "shared" / "presets.json").read_text(encoding="utf-8"))


class FakeHost:
    """Minimal provider: /replicas, /audit, /demo/tamper; `off` makes data endpoints answer 503."""

    def __init__(self):
        self.store: dict[str, bytes] = {}
        self.leaves: dict[str, list[bytes]] = {}
        self.off = False
        self.token = "tok-" + uuid.uuid4().hex[:8]
        host = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _send(self, code, body=b"", ctype="application/json"):
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def _guard(self):
                if self.headers.get("X-Provider-Token") != host.token:
                    self._send(401, b'{"error":{"code":"UNAUTHORIZED","message":"x"}}')
                    return False
                if host.off:
                    self._send(503, b'{"error":{"code":"OFFLINE","message":"off"}}')
                    return False
                return True

            def do_PUT(self):
                if not self._guard():
                    return
                fid = self.path.rsplit("/", 1)[-1]
                data = self.rfile.read(int(self.headers["Content-Length"]))
                if hashlib.sha256(data).hexdigest() != self.headers.get("X-SHA256"):
                    return self._send(400, b'{"error":{"code":"BAD_HASH","message":"x"}}')
                host.store[fid] = data
                host.leaves[fid] = merkle.leaf_hashes(data)
                self._send(201, json.dumps({"stored_bytes": len(data)}).encode())

            def do_GET(self):
                if not self._guard():
                    return
                fid = self.path.rsplit("/", 1)[-1]
                if fid not in host.store:
                    return self._send(404, b'{"error":{"code":"NOT_FOUND","message":"x"}}')
                self._send(200, host.store[fid], "application/octet-stream")

            def do_DELETE(self):
                if not self._guard():
                    return
                fid = self.path.rsplit("/", 1)[-1]
                host.store.pop(fid, None)
                host.leaves.pop(fid, None)
                self._send(204)

            def do_POST(self):
                if self.path == "/demo/tamper":
                    for fid, data in host.store.items():
                        host.store[fid] = os.urandom(len(data))  # keep the .leaves sidecar
                    return self._send(200, b"{}")
                if not self._guard():
                    return
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                fid = body["file_id"]
                if fid not in host.store:
                    return self._send(404, b'{"error":{"code":"NOT_FOUND","message":"x"}}')
                data = host.store[fid]
                items = [{"leaf": i, "leaf_b64": base64.b64encode(data[i * 1024:(i + 1) * 1024]).decode(),
                          "proof": merkle.merkle_proof(host.leaves[fid], i)} for i in body["leaves"]]
                self._send(200, json.dumps({"file_id": fid, "nonce": body["nonce"], "items": items}).encode())

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def stop(self):
        self.server.shutdown()
        self.server.server_close()


MONDAY_10 = datetime(2026, 12, 14, 10, 0, tzinfo=IST)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="bz-int-")
        cfg = json.loads(json.dumps(DEFAULTS))
        cfg["data_dir"] = str(pathlib.Path(self.tmp) / "data")
        self.cfg = cfg
        mods = Modules(placement=placement, integrity=integrity, ledger=fallbacks.ledger, merkle=merkle)
        self.ctx = CoordinatorContext(cfg, mods, SimClock(360, "10:00", True))
        self.ctx.clock.set(sim_now=MONDAY_10, paused=True)
        self.events: list[tuple[str, dict]] = []
        real_emit = self.ctx.emit

        def emit(t, d):
            self.events.append((t, d))
            real_emit(t, d)

        self.ctx.emit = emit
        self.hosts: dict[str, FakeHost] = {}
        conn = self.ctx.db()
        conn.execute("INSERT INTO users(id, name, kdf_salt, auth_hash, created_at) VALUES ('u1','asha','s','h','t')")
        conn.commit()
        conn.close()

    def tearDown(self):
        for h in self.hosts.values():
            h.stop()
        self.ctx.close_db()
        shutil.rmtree(self.tmp, ignore_errors=True)

    # helpers ---------------------------------------------------------------
    def add_host(self, name, preset="always", state="vetting"):
        h = FakeHost()
        pid = uuid.uuid4().hex
        self.hosts[pid] = h
        conn = self.ctx.db()
        conn.execute("INSERT INTO providers(id, name, owner_name, device_type, url, token, capacity_bytes, schedule_json,"
                     " state, reputation, created_at, last_seen_real) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                     (pid, name, name, "desktop", h.url, h.token, 10**9, json.dumps(PRESETS[preset]), state, 0.5,
                      f"2026-12-01T00:00:{len(self.hosts):02d}Z", iso_real()))
        conn.commit()
        conn.close()
        return pid

    def beat(self, *pids):
        conn = self.ctx.db()
        for pid in pids:
            conn.execute("UPDATE providers SET last_seen_real=? WHERE id=?", (iso_real(), pid))
        conn.commit()
        conn.close()

    def silence(self, pid):
        conn = self.ctx.db()
        conn.execute("UPDATE providers SET last_seen_real=? WHERE id=?", ("2020-01-01T00:00:00Z", pid))
        conn.commit()
        conn.close()

    def new_file(self, holders, size=5000):
        data = os.urandom(size)
        fid = uuid.uuid4().hex
        (self.ctx.staging_dir / f"{fid}.bz1").write_bytes(data)
        root, n = merkle.merkle_root(data)
        conn = self.ctx.db()
        conn.execute("INSERT INTO files(id, owner_id, enc_name, size_cipher, sha256, merkle_root, leaf_count, in_staging,"
                     " created_sim) VALUES (?,?,?,?,?,?,?,1,?)",
                     (fid, "u1", "bmFtZQ==", size, hashlib.sha256(data).hexdigest(), root, n, MONDAY_10.isoformat()))
        for pid in holders:
            conn.execute("INSERT INTO replicas(file_id, provider_id, status, updated_real) VALUES (?,?,'pending',?)",
                         (fid, pid, iso_real()))
        conn.commit()
        conn.close()
        return fid, data

    def rstatus(self, fid):
        conn = self.ctx.db()
        rows = {r["provider_id"]: r["status"] for r in conn.execute("SELECT * FROM replicas WHERE file_id=?", (fid,))}
        conn.close()
        return rows

    def prov(self, pid):
        conn = self.ctx.db()
        row = conn.execute("SELECT * FROM providers WHERE id=?", (pid,)).fetchone()
        conn.close()
        return row

    def run_async(self, coro_fn):
        async def go():
            self.ctx.http = httpx.AsyncClient()
            try:
                return await coro_fn()
            finally:
                await self.ctx.http.aclose()
        return asyncio.run(go())

    def types(self):
        return [t for t, _ in self.events]


class TestDeliveryAndAudit(Base):
    def test_deliver_to_three_then_staging_deleted(self):
        a, b, c = (self.add_host(n) for n in "ABC")
        fid, data = self.new_file([a, b, c])
        self.run_async(lambda: integrity.deliver_now(self.ctx, fid))
        self.assertEqual(set(self.rstatus(fid).values()), {"stored"})
        self.assertFalse((self.ctx.staging_dir / f"{fid}.bz1").exists())
        for pid in (a, b, c):
            self.assertEqual(self.hosts[pid].store[fid], data)
        self.assertIn(("file.status", {"file_id": fid, "status": "stored", "good_copies": 3, "online_copies_now": 3}),
                      self.events)

    def test_offline_holder_stays_pending(self):
        a, b, c = (self.add_host(n) for n in "ABC")
        self.silence(c)
        fid, _ = self.new_file([a, b, c])
        self.run_async(lambda: integrity.deliver_now(self.ctx, fid))
        self.assertEqual(self.rstatus(fid)[c], "pending")
        self.assertTrue((self.ctx.staging_dir / f"{fid}.bz1").exists())  # still needed

    def test_audit_pass_and_verify(self):
        a, b, c = (self.add_host(n) for n in "ABC")
        fid, _ = self.new_file([a, b, c])

        async def go():
            await integrity.deliver_now(self.ctx, fid)
            await integrity.audit_round(self.ctx)
            return await integrity.verify_file(self.ctx, fid)

        v = self.run_async(go)
        self.assertEqual({h["result"] for h in v["holders"]}, {"pass"})
        self.assertGreater(self.prov(a)["reputation"] + self.prov(b)["reputation"] + self.prov(c)["reputation"], 1.5)
        self.assertIn("audit.result", self.types())

    def test_tamper_corrupt_then_repair_onto_fourth(self):
        a, b, c = (self.add_host(n) for n in "ABC")
        d = self.add_host("D")
        fid, data = self.new_file([a, b, c])

        async def go():
            await integrity.deliver_now(self.ctx, fid)
            self.hosts[a].store[fid] = os.urandom(len(data))  # ransomware
            v = await integrity.verify_file(self.ctx, fid)
            await integrity.repair_round(self.ctx)   # plan the repair
            await integrity.repair_round(self.ctx)   # deliver + retire the bad copy
            return v

        v = self.run_async(go)
        self.assertEqual({h["provider_id"]: h["result"] for h in v["holders"]}[a], "fail")
        st = self.rstatus(fid)
        self.assertEqual(st[d], "stored")
        self.assertEqual(st[a], "removed")
        self.assertEqual(sorted(s for s in st.values() if s == "stored"), ["stored"] * 3)
        self.assertEqual(self.prov(a)["bad_proofs"], 1)
        self.assertNotIn(fid, self.hosts[a].store)
        self.assertIn("repair.started", self.types())
        self.assertIn("repair.done", self.types())

    def test_download_skips_corrupt_holder(self):
        a, b, c = (self.add_host(n) for n in "ABC")
        fid, data = self.new_file([a, b, c])

        async def go():
            await integrity.deliver_now(self.ctx, fid)
            # corrupt every holder but one
            first = sorted((a, b, c))[0]
            for pid in (a, b, c):
                if pid != first:
                    self.hosts[pid].store[fid] = os.urandom(len(data))
            return await integrity.fetch_replica(self.ctx, fid), first

        (got, first) = self.run_async(go)
        self.assertEqual(got, (data, first))


class TestScheduleRules(Base):
    def test_scheduled_off_is_never_penalised(self):
        """The team's core rule."""
        m = self.add_host("Morning", "morning")
        e, n = self.add_host("Evening", "evening"), self.add_host("Night", "night")
        fid, _ = self.new_file([m, e, n])
        self.run_async(lambda: integrity.deliver_now(self.ctx, fid))
        rep_before = self.prov(m)["reputation"]
        # 20:00: the morning host is off by schedule and sends no heartbeats
        self.ctx.clock.set(sim_now=MONDAY_10.replace(hour=20))
        self.silence(m)
        self.assertEqual(self.ctx.provider_status(self.prov(m)), "offline_expected")

        async def go():
            for _ in range(3):
                await integrity.liveness_round(self.ctx)
                await integrity.audit_round(self.ctx)
                await integrity.repair_round(self.ctx)
            self.ctx.clock.advance(9 * 60)  # 05:00 next day: still off by schedule, 9 sim hours later
            await integrity.liveness_round(self.ctx)
        self.run_async(go)
        self.assertEqual(self.rstatus(fid)[m], "stored")
        self.assertEqual(self.prov(m)["reputation"], rep_before)
        self.assertEqual(self.prov(m)["audits_fail"], 0)
        self.assertIsNone(self.prov(m)["unexpected_since_sim"])
        self.assertNotIn("replica.failed", self.types())

    def test_unexpected_off_suspect_lost_repaired(self):
        a, b, c = (self.add_host(n) for n in "ABC")
        spare = self.add_host("Spare")
        fid, _ = self.new_file([a, b, c])

        async def go():
            await integrity.deliver_now(self.ctx, fid)
            self.silence(c)  # promised 24 h, gone
            await integrity.liveness_round(self.ctx)
            s1 = self.rstatus(fid)[c]
            await integrity.repair_round(self.ctx)  # suspect still counts: no repair yet
            s1b = self.rstatus(fid).get(spare)
            self.ctx.clock.advance(12 * 60 + 1)
            await integrity.liveness_round(self.ctx)
            s2 = self.rstatus(fid)[c]
            await integrity.repair_round(self.ctx)
            await integrity.repair_round(self.ctx)
            return s1, s1b, s2

        s1, s1b, s2 = self.run_async(go)
        self.assertEqual((s1, s1b, s2), ("suspect", None, "lost"))
        st = self.rstatus(fid)
        self.assertEqual(st[spare], "stored")
        self.assertEqual(st[c], "to_remove")  # removed once it comes back online

    def test_repair_between_hosts_that_never_overlap(self):
        """A good holder and the new holder are never on together: the coordinator re-stages a copy."""
        a, b, c = (self.add_host(n) for n in "ABC")
        spare = self.add_host("Spare")
        fid, data = self.new_file([a, b, c])

        async def go():
            await integrity.deliver_now(self.ctx, fid)
            self.assertFalse((self.ctx.staging_dir / f"{fid}.bz1").exists())
            conn = self.ctx.db()
            conn.execute("UPDATE replicas SET status='lost' WHERE file_id=? AND provider_id=?", (fid, c))
            conn.commit()
            conn.close()
            self.silence(spare)                      # new holder is off right now
            await integrity.repair_round(self.ctx)   # plans the spare + re-stages from A/B
            staged = (self.ctx.staging_dir / f"{fid}.bz1").exists()
            self.silence(a)
            self.silence(b)                          # every good holder goes off...
            self.beat(spare)                         # ...and only then the spare comes on
            await integrity.repair_round(self.ctx)
            return staged

        self.assertTrue(self.run_async(go))
        self.assertEqual(self.rstatus(fid)[spare], "stored")
        self.assertEqual(self.hosts[spare].store[fid], data)

    def test_no_penalty_when_host_switches_off_by_schedule(self):
        m = self.add_host("Morning", "morning")
        fid, _ = self.new_file([m])
        self.run_async(lambda: integrity.deliver_now(self.ctx, fid))
        self.ctx.clock.set(sim_now=MONDAY_10.replace(hour=15))  # off by schedule, heartbeat still fresh
        self.hosts[m].off = True                                # host answers 503 OFFLINE
        v = self.run_async(lambda: integrity.verify_file(self.ctx, fid))
        self.assertEqual(v["holders"][0]["result"], "offline_expected")
        self.assertEqual((self.prov(m)["audits_fail"], self.prov(m)["reputation"]), (0, 0.5))

    def test_holder_returns_suspect_to_stored(self):
        a, b, c = (self.add_host(n) for n in "ABC")
        fid, _ = self.new_file([a, b, c])

        async def go():
            await integrity.deliver_now(self.ctx, fid)
            self.silence(b)
            await integrity.liveness_round(self.ctx)
            mid = self.rstatus(fid)[b]
            self.beat(b)
            await integrity.liveness_round(self.ctx)
            await asyncio.sleep(0.3)  # the re-check audit runs as a task
            return mid

        mid = self.run_async(go)
        self.assertEqual(mid, "suspect")
        self.assertEqual(self.rstatus(fid)[b], "stored")
        self.assertIsNone(self.prov(b)["unexpected_since_sim"])


class TestVettingReceiptsExit(Base):
    def test_promoted_after_ten_passes(self):
        a = self.add_host("A")
        fid, _ = self.new_file([a])

        async def go():
            await integrity.deliver_now(self.ctx, fid)
            for _ in range(10):
                await integrity.verify_file(self.ctx, fid)
        self.run_async(go)
        self.assertEqual(self.prov(a)["state"], "active")
        self.assertIn(("provider.state", {"provider_id": a, "state": "active", "reason": "promoted"}), self.events)

    def test_bad_proofs_suspend(self):
        a, b, c = (self.add_host(n) for n in "ABC")
        f1, d1 = self.new_file([a, b, c])
        f2, d2 = self.new_file([a, b, c])

        async def go():
            await integrity.deliver_now(self.ctx, f1)
            await integrity.deliver_now(self.ctx, f2)
            self.hosts[a].store[f1] = os.urandom(len(d1))
            self.hosts[a].store[f2] = os.urandom(len(d2))
            await integrity.verify_file(self.ctx, f1)
            await integrity.verify_file(self.ctx, f2)
        self.run_async(go)
        self.assertEqual(self.prov(a)["state"], "suspended")

    def test_receipt_signature(self):
        a, b, c = (self.add_host(n) for n in "ABC")
        fid, _ = self.new_file([a, b, c])
        receipt, sig = integrity.make_receipt(self.ctx, fid)
        self.assertEqual(len(base64.b64decode(sig)), 64)
        self.assertEqual(receipt["holders"], sorted([a, b, c]))
        self.assertEqual(receipt["coverage_bp"], 10000)
        conn = self.ctx.db()
        canonical = conn.execute("SELECT receipt_json FROM files WHERE id=?", (fid,)).fetchone()[0]
        conn.close()
        pub = receipts.private_key(self.ctx).public_key()
        self.assertTrue(receipts.verify(pub, canonical, sig))
        self.assertFalse(receipts.verify(pub, canonical.replace("10000", "9999"), sig))
        jwk = integrity.receipt_public_jwk(self.ctx)
        x = int.from_bytes(base64.urlsafe_b64decode(jwk["x"] + "=="), "big")
        y = int.from_bytes(base64.urlsafe_b64decode(jwk["y"] + "=="), "big")
        self.assertTrue(receipts.verify(ec.EllipticCurvePublicNumbers(x, y, ec.SECP256R1()).public_key(),
                                        canonical, sig))

    def test_graceful_exit_rehomes(self):
        a, b, c = (self.add_host(n) for n in "ABC")
        d = self.add_host("D")
        fid, data = self.new_file([a, b, c])

        async def go():
            await integrity.deliver_now(self.ctx, fid)
            await integrity.request_exit(self.ctx, c, timeout_s=5)
        self.run_async(go)
        st = self.rstatus(fid)
        self.assertEqual(st[d], "stored")
        self.assertEqual(st[c], "removed")
        self.assertNotIn(fid, self.hosts[c].store)
        self.assertEqual(self.hosts[d].store[fid], data)


if __name__ == "__main__":
    unittest.main()
