"""The database pool, and that background and list work doesn't grow with one query per file.

python -m unittest coordinator.test_speed
"""
from __future__ import annotations

import asyncio
import json
import pathlib
import shutil
import sys
import tempfile
import unittest
import uuid

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import integrity  # noqa: E402
import placement  # noqa: E402
from coordinator import fallbacks, views  # noqa: E402
from coordinator.context import CoordinatorContext  # noqa: E402
from coordinator.modules import Modules  # noqa: E402
from integrity import core  # noqa: E402
from shared import merkle  # noqa: E402
from shared.clock import iso_real  # noqa: E402
from shared.config import DEFAULTS  # noqa: E402

PRESETS = json.loads((ROOT / "shared" / "presets.json").read_text(encoding="utf-8"))


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="bz-speed-")
        cfg = json.loads(json.dumps(DEFAULTS))
        cfg.update(data_dir=self.tmp, demo_mode=False, replicas=1, dynamic_placement=True, standby_hosts=["standby"])
        cfg["clock"]["speed"] = 1
        self.ctx = CoordinatorContext(cfg, Modules(placement=placement, integrity=integrity, ledger=fallbacks.ledger,
                                                   merkle=merkle))
        conn = self.ctx.db()
        conn.execute("INSERT INTO users(id, name, kdf_salt, auth_hash, created_at) VALUES ('u','u','s','h','t')")
        for pid in ("laptop", "phone", "standby"):
            conn.execute("INSERT INTO providers(id, name, owner_name, device_type, url, token, capacity_bytes, "
                         "schedule_json, state, created_at, last_seen_real) VALUES (?,?,'o','laptop',"
                         "'http://127.0.0.1:1','x',?,?,'active',?,?)",
                         (pid, pid, 10**12, json.dumps(PRESETS["always"]), pid, iso_real()))
        conn.commit()
        conn.close()

    def tearDown(self):
        self.ctx.close_db()
        shutil.rmtree(self.tmp)   # fails on Windows if a connection were still open

    def add_files(self, n):
        conn = self.ctx.db()
        for i in range(n):
            fid = uuid.uuid4().hex
            conn.execute("INSERT INTO files(id, owner_id, enc_name, size_cipher, sha256, merkle_root, leaf_count, "
                         "in_staging, created_sim) VALUES (?,'u','bmFt',1000,'0','0',1,0,'t')", (fid,))
            conn.execute("INSERT INTO replicas(file_id, provider_id, status, updated_real) VALUES (?,?,'stored','t')",
                         (fid, "laptop" if i % 2 else "phone"))
        conn.commit()
        conn.close()

    def count_queries(self, fn) -> int:
        """Statements run by fn on every connection it takes."""
        seen, take = [], self.ctx._pool.take

        def traced():
            conn = take()
            conn.set_trace_callback(seen.append)
            return conn
        self.ctx._pool.take = traced
        try:
            fn()
        finally:
            self.ctx._pool.take = take
        return len(seen)


class TestPool(Base):
    def test_a_closed_connection_is_reused(self):
        a = self.ctx.db()
        a.close()
        b = self.ctx.db()
        self.assertIs(a, b)
        b.close()

    def test_two_callers_never_share_one(self):
        a, b = self.ctx.db(), self.ctx.db()
        self.assertIsNot(a, b)
        a.execute("UPDATE users SET name='changed'")
        self.assertEqual(b.execute("SELECT name FROM users").fetchone()["name"], "u")   # not committed yet
        a.close()
        b.close()

    def test_closing_twice_doesnt_hand_it_out_twice(self):
        a = self.ctx.db()
        a.close()
        a.close()
        b, c = self.ctx.db(), self.ctx.db()
        self.assertIsNot(b, c)
        b.close()
        c.close()

    def test_close_rolls_back_uncommitted_work(self):
        a = self.ctx.db()
        a.execute("UPDATE users SET name='changed'")
        a.close()
        b = self.ctx.db()
        self.assertFalse(b.in_transaction)
        self.assertEqual(b.execute("SELECT name FROM users").fetchone()["name"], "u")
        b.close()


class TestQueriesDontGrowWithFiles(Base):
    def measure(self, fn):
        self.add_files(5)
        fn()   # the first pass also announces each file's status
        few = self.count_queries(fn)
        self.add_files(100)
        fn()
        return few, self.count_queries(fn)

    def test_repair_pass(self):
        few, many = self.measure(lambda: asyncio.run(core.repair_round(self.ctx)))
        self.assertGreater(few, 0)
        self.assertEqual(few, many)

    def test_file_list(self):
        def ls():
            conn = self.ctx.db()
            rows = conn.execute("SELECT * FROM files").fetchall()
            self.assertEqual(len(views.file_infos(self.ctx, conn, rows)), len(rows))
            conn.close()
        few, many = self.measure(ls)
        self.assertGreater(few, 0)
        self.assertEqual(few, many)


if __name__ == "__main__":
    unittest.main()
