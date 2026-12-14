"""python -m unittest discover -s placement -p "test_*.py"   (from ROOT)"""
from __future__ import annotations

import json
import pathlib
import sys
import time
import unittest
from datetime import datetime, timedelta, timezone

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import placement as P  # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))
PRESETS = json.loads((ROOT / "shared" / "presets.json").read_text(encoding="utf-8"))


def at(day: int, hh: int, mm: int = 0) -> datetime:
    """day 0 = a Monday (14 Dec 2026)."""
    return datetime(2026, 12, 14, hh, mm, tzinfo=IST) + timedelta(days=day)


def cand(cid, preset, state="active", rep=0.5, free=10**9, owner=None):
    return {"id": cid, "state": state, "free_bytes": free, "schedule": PRESETS[preset], "reputation": rep,
            "owner_name": owner or cid}


LAUNCHER = [cand("A", "morning", owner="Ravi", free=20 * 10**9), cand("B", "evening", owner="Sana", free=10 * 10**9),
            cand("C", "night", owner="Arjun", free=20 * 10**9), cand("D", "office", owner="Meera", free=15 * 10**9),
            cand("E", "student", owner="Kiran", free=8 * 10**9), cand("F", "night", owner="Divya", free=4 * 10**9)]


class TestValidation(unittest.TestCase):
    def test_presets_validate(self):
        self.assertEqual(set(PRESETS), {"always", "morning", "evening", "night", "office", "student", "lab"})
        for p in PRESETS.values():
            P.validate_schedule(p)

    def test_normalize(self):
        n = P.validate_schedule({"windows": [{"days": ["*"], "start": "09:07", "end": "17:52"}]})
        self.assertEqual(n["windows"], [{"days": list(P.DAYS), "start": "09:00", "end": "18:00"}])
        self.assertEqual(n["label"], "Daily 09:00–18:00")
        n = P.validate_schedule({"windows": [{"days": ["FRI", "mon", "tue", "wed", "thu", "mon"],
                                              "start": "09:00", "end": "24:00"}]})
        self.assertEqual(n["windows"][0]["days"], ["mon", "tue", "wed", "thu", "fri"])
        self.assertEqual(n["windows"][0]["end"], "24:00")
        self.assertEqual(n["label"], "Mon–Fri 09:00–24:00")
        self.assertEqual(P.validate_schedule(PRESETS["night"])["label"], "Night shift 22:00–06:00")

    def test_errors(self):
        bad = [
            {},
            {"windows": []},
            {"windows": [{"days": ["xyz"], "start": "09:00", "end": "10:00"}]},
            {"windows": [{"days": ["mon"], "start": "09:00", "end": "09:00"}]},
            {"windows": [{"days": ["mon"], "start": "9am", "end": "10:00"}]},
            {"windows": [{"days": ["mon"], "start": "09:00", "end": "09:30"}]},  # < 1 h/week
            {"windows": [{"days": ["mon"], "start": "25:00", "end": "10:00"}]},
        ]
        for s in bad:
            with self.assertRaises(ValueError, msg=s):
                P.validate_schedule(s)


class TestSlots(unittest.TestCase):
    def test_overnight_wrap(self):
        slots = P.schedule_slots({"windows": [{"days": ["sun"], "start": "22:00", "end": "06:00"}]})
        self.assertEqual(sum(slots), 32)
        self.assertTrue(all(slots[0:24]))           # Mon 00:00–06:00
        self.assertTrue(all(slots[672 - 8:]))       # Sun 22:00–24:00
        self.assertFalse(slots[24])

    def test_time_queries_morning(self):
        m = PRESETS["morning"]
        self.assertTrue(P.is_online(m, at(0, 13, 50)))
        self.assertFalse(P.is_online(m, at(0, 14, 0)))
        self.assertFalse(P.is_online(m, at(0, 14, 10)))
        self.assertTrue(P.near_boundary(m, at(0, 13, 50)))
        self.assertTrue(P.near_boundary(m, at(0, 14, 10)))
        self.assertFalse(P.near_boundary(m, at(0, 11, 0)))
        self.assertEqual(P.next_change(m, at(0, 13, 50)), at(0, 14, 0))
        self.assertEqual(P.next_online(m, at(0, 14, 10)), at(1, 6, 0))
        self.assertEqual(P.next_online(m, at(0, 13, 50)), at(0, 13, 50))
        self.assertIsNone(P.next_change(PRESETS["always"], at(0, 1)))
        # Sunday-night roll-over: night preset is on at Mon 03:00
        self.assertTrue(P.is_online(PRESETS["night"], at(0, 3)))


class TestCoverage(unittest.TestCase):
    def test_shift_presets(self):
        c = P.coverage([PRESETS["morning"], PRESETS["evening"], PRESETS["night"]])
        self.assertEqual((c["c1"], c["c2"], c["expected"], c["gaps"]), (1.0, 0.0, 1.0, []))
        self.assertEqual(len(c["per_hour"]), 168)
        self.assertEqual(set(c["per_hour"]), {1})
        self.assertEqual(P.coverage([PRESETS["always"]])["c1"], 1.0)

    def test_office_alone(self):
        c = P.coverage([PRESETS["office"]])
        self.assertAlmostEqual(c["c1"], 45 / 168)
        self.assertIn({"day": "fri", "start": "18:00", "end": "09:00", "hours": 63.0}, c["gaps"])

    def test_empty(self):
        self.assertEqual(P.coverage([])["gaps"], [{"day": "*", "start": "00:00", "end": "24:00", "hours": 168.0}])

    def test_expected_with_probs(self):
        probs = [[0.5] * 672]
        self.assertAlmostEqual(P.coverage([PRESETS["always"]], probs)["expected"], 0.5)


class TestChooseHolders(unittest.TestCase):
    def test_launcher_hosts(self):
        r = P.choose_holders(LAUNCHER, 1000)
        self.assertEqual(sorted(r["holders"]), ["A", "B", "C"])
        self.assertEqual(r["c1"], 1.0)
        self.assertIsNone(r["warning"])

    def test_repair_with_spare_night_host(self):
        cands = [c for c in LAUNCHER if c["id"] != "C"]
        r = P.choose_holders(cands, 1000, keep=["A", "B"])
        self.assertEqual(r["holders"], ["A", "B", "F"])
        self.assertEqual(r["c1"], 1.0)

    def test_repair_gap_warning(self):
        cands = [c for c in LAUNCHER if c["id"] != "A"]
        r = P.choose_holders(cands, 1000, keep=["B", "C"])
        self.assertLess(r["c1"], 1.0)
        self.assertEqual(r["holders"][:2], ["B", "C"])
        self.assertIn("06:00–09:00", r["warning"])

    def test_bootstrap_all_vetting(self):
        cands = [dict(c, state="vetting") for c in LAUNCHER]
        r = P.choose_holders(cands, 1000)
        self.assertEqual(len(r["holders"]), 3)
        self.assertEqual(r["c1"], 1.0)
        self.assertIsNone(r["warning"])

    def test_two_candidates(self):
        r = P.choose_holders(LAUNCHER[:2], 1000)
        self.assertEqual(sorted(r["holders"]), ["A", "B"])
        self.assertIn("Only 2 devices", r["warning"])

    def test_vetting_limit(self):
        cands = [cand("A", "morning", "vetting"), cand("B", "evening", "vetting"), cand("C", "night"),
                 cand("A2", "morning"), cand("B2", "evening")]
        r = P.choose_holders(cands, 1000)
        vet = [h for h in r["holders"] if h in ("A", "B")]
        self.assertLessEqual(len(vet), 1)
        self.assertEqual(r["c1"], 1.0)

    def test_space_and_state_filters(self):
        cands = [cand("A", "morning", free=10), cand("B", "evening", state="suspended"), cand("C", "night")]
        r = P.choose_holders(cands, 1000)
        self.assertEqual(r["holders"], ["C"])

    def test_predictions_change_the_choice(self):
        pred = {"C": [0.1] * 672}  # C says night but is rarely on
        r = P.choose_holders(LAUNCHER, 1000, predicted=pred)
        self.assertEqual(sorted(r["holders"]), ["A", "B", "F"])

    def test_performance_25(self):
        presets = ["morning", "evening", "night", "office", "student", "lab"]
        cands = [cand(f"h{i:02d}", presets[i % 6], rep=0.5 + i / 100) for i in range(25)]
        t = time.perf_counter()
        r = P.choose_holders(cands, 1000)
        self.assertLess(time.perf_counter() - t, 1.0)
        self.assertEqual(r["c1"], 1.0)


if __name__ == "__main__":
    unittest.main()
