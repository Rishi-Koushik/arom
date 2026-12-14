"""End-to-end test: real coordinator + 6 real hosts (separate processes), a Python client acting as the browser.

python tests\\e2e_test.py          (from ROOT; ~1 minute; uses ports 8100 and 9101–9106)
"""
from __future__ import annotations

import os
import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from helpers import Client, System, bz, unique, wait_until  # noqa: E402


class EndToEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sys = System(n_providers=6, speed=3600, port=8100, base_port=9100).start()
        cls.client = Client(cls.sys.base)

    @classmethod
    def tearDownClass(cls):
        cls.sys.stop()

    def test_1_kdf_vector(self):
        k = bz.derive_user_keys("correct horse battery staple", "AAECAwQFBgcICQoLDA0ODw==")
        self.assertEqual(k["auth_key"].hex(), "41e5328a73837c331567e82031183e425d8300a5a5b98a07b69225a7aa44e365")

    def test_2_full_flow(self):
        s, c = self.sys, self.client
        name, pw = unique("asha"), "a long demo password"
        c.signup(name, pw)
        c2 = Client(s.base)
        c2.login(name, pw)
        self.assertEqual(c2.user_id, c.user_id)

        files = {"note.txt": b"hello \\0!!", "one-mib-plus.bin": os.urandom(1048577),
                 "random-5mb.bin": os.urandom(5 * 1024 * 1024)}
        s.goto(10)  # morning: Lab-PC-A is on, the evening and night hosts are off by schedule
        infos = {}
        t0 = time.perf_counter()
        for fname, data in files.items():
            info = c.upload(data, fname)
            infos[fname] = info
            self.assertEqual(len(info["holders"]), 3, info)
            self.assertEqual(info["coverage"]["c1"], 1.0)
            labels = sorted(s.provider(s.name_of(h["provider_id"]))["schedule_label"] for h in info["holders"])
            self.assertEqual([lb.split()[0] for lb in labels], ["Evening", "Morning", "Night"])
            self.assertTrue(all("url" in h and "device_type" in h for h in info["holders"]))
            self.assertTrue(c.receipt_ok(info["file_id"]))
        print(f"\n  uploaded 3 files in {time.perf_counter() - t0:.2f} s")

        # The other two hosts get their copies when their shifts start; then staging is deleted.
        fids = [i["file_id"] for i in infos.values()]
        s.cycle_until(lambda: all(c.file(f)["good_copies"] == 3 for f in fids), what="3 stored copies")
        wait_until(lambda: not any(s.staged(f) for f in fids), 10, what="staging cleanup")

        for fname, data in files.items():
            fid = infos[fname]["file_id"]
            got, got_name, served = wait_until(lambda: c.download(fid, infos[fname]["enc_name"]), 10,
                                               what=f"download {fname}")
            self.assertEqual(got, data)
            self.assertEqual(got_name, fname)
            self.assertNotEqual(served, "staging")
            v = c.verify(fid)
            self.assertTrue(all(h["result"] in ("pass", "offline_expected") for h in v["holders"]), v)
            self.assertIn("pass", [h["result"] for h in v["holders"]])
            self.assertTrue(c.receipt_ok(fid))

        # Location record (CONTRACT-CHANGES #1/#2): what moved since the start
        ch = c.location_changes(since=0)
        self.assertTrue(any(x["type"] == "replica.stored" for x in ch["changes"]))
        self.assertEqual({f["file_id"] for f in ch["files"]}, set(fids))

    def test_3_privacy(self):
        """The server never sees the password or plaintext: only a hash of the auth key and ciphertext."""
        s = self.sys
        c = Client(s.base)
        c.signup(unique("priv"), "secret password 123")
        secret = b"TOP SECRET plaintext marker 123456789"
        info = c.upload(secret * 50, "secret.txt")
        blob = (s.data / "staging" / f"{info['file_id']}.bz1")
        if blob.exists():
            self.assertNotIn(b"TOP SECRET", blob.read_bytes())
        db = (s.data / "coordinator.db").read_bytes()
        self.assertNotIn(b"secret password", db)
        self.assertNotIn(b"secret.txt", db)
        self.assertNotIn(b"TOP SECRET", db)


if __name__ == "__main__":
    unittest.main(verbosity=2)
