"""python -m unittest discover -s ledger -p "test_*.py"   (from ROOT)"""
from __future__ import annotations

import json
import pathlib
import shutil
import sys
import tempfile
import unittest
from datetime import datetime, timedelta

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import ledger  # noqa: E402
import placement  # noqa: E402
from coordinator import fallbacks  # noqa: E402
from coordinator.context import CoordinatorContext  # noqa: E402
from coordinator.modules import Modules  # noqa: E402
from shared.clock import IST, SimClock, iso_real  # noqa: E402
from shared.config import DEFAULTS  # noqa: E402

PRESETS = json.loads((ROOT / "shared" / "presets.json").read_text(encoding="utf-8"))
MONDAY_10 = datetime(2026, 12, 14, 10, 0, tzinfo=IST)
TIERS = DEFAULTS["pricing"]["tiers"]


class TestPricing(unittest.TestCase):
    def test_tiers(self):
        self.assertEqual(ledger.tiered_monthly_paise(100, TIERS)[0], 3000)
        self.assertEqual(ledger.tiered_monthly_paise(1200, TIERS)[0], 29500)
        self.assertEqual(ledger.tiered_monthly_paise(2000, TIERS)[0], 45500)
        self.assertEqual(ledger.tiered_monthly_paise(12000, TIERS)[0], 3000 + 22500 + 180000 + 36000)
        self.assertEqual(ledger.tiered_monthly_paise(0, TIERS)[0], 0)
        self.assertEqual([b["gb"] for b in ledger.tiered_monthly_paise(1200, TIERS)[1]], [100, 900, 200])

    def test_quote_1200(self):
        q = ledger.quote(1200, DEFAULTS)
        self.assertEqual(q["ours_paise"], 29500)
        self.assertEqual((q["google_one_paise"], q["google_plan"]), (65000, "2000 GB plan"))
        self.assertEqual(q["b2_paise"], 72558)
        self.assertEqual(q["cost_to_us_paise"], 20400)
        self.assertEqual(q["margin_paise"], 9100)
        self.assertEqual(ledger.quote(5000, DEFAULTS)["google_plan"], "no single plan")


class TestAccrual(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="bz-ledger-")
        cfg = json.loads(json.dumps(DEFAULTS))
        cfg["data_dir"] = str(pathlib.Path(self.tmp) / "data")
        self.ctx = CoordinatorContext(cfg, Modules(placement=placement, integrity=fallbacks.integrity,
                                                   ledger=ledger), SimClock(360, "10:00", True))
        self.ctx.clock.set(sim_now=MONDAY_10, paused=True)
        self.events = []
        self.ctx.emit = lambda t, d: self.events.append((t, d))
        self.conn = self.ctx.db()
        self.conn.execute("INSERT INTO users(id,name,kdf_salt,auth_hash,created_at) VALUES ('u1','asha','s','h','t')")

    def tearDown(self):
        self.conn.close()
        self.ctx.close_db()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def host(self, pid, preset, state="active", seen=True):
        self.conn.execute("INSERT INTO providers(id,name,owner_name,device_type,url,token,capacity_bytes,schedule_json,"
                          "state,created_at,last_seen_real) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                          (pid, pid, pid, "desktop", "http://x", "t", 10**9, json.dumps(PRESETS[preset]), state, "t",
                           iso_real() if seen else None))

    def file(self, fid, nbytes, holders):
        self.conn.execute("INSERT INTO files(id,owner_id,enc_name,size_cipher,sha256,merkle_root,leaf_count,in_staging,"
                          "created_sim) VALUES (?,?,?,?,?,?,?,0,?)", (fid, "u1", "n", nbytes, "s", "r", 1, "t"))
        for h in holders:
            self.conn.execute("INSERT INTO replicas(file_id,provider_id,status,updated_real) VALUES (?,?,'stored','t')",
                              (fid, h))
        self.conn.commit()

    def rows(self, party_id=None, kind=None):
        q = "SELECT * FROM ledger WHERE 1=1" + (" AND party_id=?" if party_id else "") + (" AND kind=?" if kind else "")
        return self.conn.execute(q, [x for x in (party_id, kind) if x]).fetchall()

    def test_demo_scale_and_idempotency(self):
        self.host("A", "always")
        self.file("f1", 5_000_000, ["A"])  # 5 MB × 1000 = 5 GB
        ledger.on_sim_hour(self.ctx, MONDAY_10)
        ledger.on_sim_hour(self.ctx, MONDAY_10)  # same hour again: no-op
        charges = self.rows("u1", "charge")
        self.assertEqual(len(charges), 1)
        self.assertAlmostEqual(charges[0]["amount_paise"], 5 * 30 / 720)
        ledger.on_sim_hour(self.ctx, MONDAY_10 + timedelta(hours=1))
        self.assertEqual(len(self.rows("u1", "charge")), 2)
        self.assertIn("ledger.entry", [t for t, _ in self.events])

    def test_earnings_by_status_and_holds(self):
        self.host("ON", "always")                       # online, active
        self.host("SCHED_OFF", "evening", seen=False)   # 10:00 is outside 14–22: offline_expected
        self.host("GONE", "always", seen=False)         # promised 24 h, silent: offline_unexpected
        self.host("NEW", "always", state="vetting")     # online, vetting: 50 % held
        self.file("f1", 1_000_000, ["ON", "SCHED_OFF", "GONE"])
        self.file("f2", 1_000_000, ["NEW"])
        # GONE checked in during this shift, then went silent: now it is offline_unexpected
        self.conn.execute("UPDATE providers SET last_seen_real=? WHERE id='GONE'", (iso_real(),))
        self.conn.commit()
        self.ctx.provider_status(self.conn.execute("SELECT * FROM providers WHERE id='GONE'").fetchone())
        self.conn.execute("UPDATE providers SET last_seen_real='2020-01-01T00:00:00Z' WHERE id='GONE'")
        self.conn.commit()
        self.assertEqual(self.ctx.provider_status(self.conn.execute("SELECT * FROM providers WHERE id='GONE'")
                                                  .fetchone()), "offline_unexpected")
        ledger.on_sim_hour(self.ctx, MONDAY_10)
        per_hour = 1 * 5 / 720  # 1 MB × scale 1000 = 1 GB at 5 paise/GB-month
        self.assertAlmostEqual(self.rows("ON", "earn")[0]["amount_paise"], per_hour)
        self.assertAlmostEqual(self.rows("SCHED_OFF", "earn")[0]["amount_paise"], per_hour)
        self.assertEqual(self.rows("GONE"), [])
        self.assertAlmostEqual(self.rows("NEW", "hold")[0]["amount_paise"], per_hour / 2)
        self.assertAlmostEqual(self.rows("NEW", "earn")[0]["amount_paise"], per_hour / 2)

        ledger.on_provider_event(self.ctx, "NEW", "graceful_exit")
        self.assertAlmostEqual(self.rows("NEW", "release")[0]["amount_paise"], per_hour / 2)
        s = {p["provider_id"]: p for p in ledger.summary(self.ctx)["providers"]}
        self.assertAlmostEqual(s["NEW"]["held_paise"], 0)
        self.assertAlmostEqual(s["NEW"]["earned_paise"], per_hour, places=4)

    def test_bad_proof_forfeits(self):
        self.host("NEW", "always", state="vetting")
        self.file("f1", 1_000_000, ["NEW"])
        ledger.on_sim_hour(self.ctx, MONDAY_10)
        ledger.on_provider_event(self.ctx, "NEW", "bad_proof")
        self.assertEqual(len(self.rows("NEW", "forfeit")), 1)
        ledger.on_provider_event(self.ctx, "NEW", "suspended")  # nothing left to forfeit
        self.assertEqual(len(self.rows("NEW", "forfeit")), 1)
        s = ledger.summary(self.ctx)
        self.assertGreater(s["providers"][0]["forfeited_paise"], 0)
        self.assertEqual(set(s), {"demo_scale", "users", "providers", "platform"})
        self.assertEqual(s["demo_scale"], 1000)
        u = s["users"][0]
        self.assertEqual((u["user_id"], u["stored_bytes"]), ("u1", 1_000_000))
        self.assertAlmostEqual(u["monthly_estimate_paise"], 30)
        self.assertAlmostEqual(s["platform"]["margin_paise"],
                               s["platform"]["billed_paise"] - s["platform"]["paid_paise"], places=3)

    def test_lost_files_not_billed(self):
        self.host("A", "always")
        self.file("f1", 1_000_000, [])  # no stored copy and not in staging = lost
        ledger.on_sim_hour(self.ctx, MONDAY_10)
        self.assertEqual(self.rows("u1"), [])


if __name__ == "__main__":
    unittest.main()
