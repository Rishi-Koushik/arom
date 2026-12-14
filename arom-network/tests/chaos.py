"""Chaos drills a–i (tests README). Each drill starts a fresh system (coordinator + 6 hosts, speed 3600),
uploads a file, breaks something on purpose and checks the network heals.

python tests\\chaos.py              all drills
python tests\\chaos.py b d e        some drills
Exit code 0 only if every drill passes.

Hosts: Lab-PC-A morning 06–14 · Hostel-Laptop-B evening 14–22 · Library-Desktop-C night 22–06
       Faculty-PC-D office · Student-Laptop-E 17–01 · Old-Phone-F night 22–06 (the spare)
"""
from __future__ import annotations

import os
import sys
import time
import traceback
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from helpers import Client, System, unique, wait_until  # noqa: E402

A, B, C, D, E, F = ("Lab-PC-A", "Hostel-Laptop-B", "Library-Desktop-C", "Faculty-PC-D", "Student-Laptop-E",
                    "Old-Phone-F")
GOOD = ("stored",)


class Drill:
    def __init__(self, n: int):
        self.sys = System(n_providers=6, speed=3600, port=8200 + n, base_port=9200 + n * 10).start()
        self.c = Client(self.sys.base)
        self.c.signup(unique("chaos"), "chaos password 1")
        self.sys.goto(10)
        self.data = os.urandom(20_000)
        self.info = self.c.upload(self.data, "doc.bin")
        self.fid = self.info["file_id"]
        holders = {self.sys.name_of(h["provider_id"]) for h in self.info["holders"]}
        assert holders == {A, B, C}, f"expected the three shift hosts, got {holders}"
        self.sys.cycle_until(lambda: self.c.file(self.fid)["good_copies"] == 3, what="initial 3 copies")

    def stored(self) -> set[str]:
        return {n for n, s in self.sys.replica_status(self.fid).items() if s == "stored"}

    def status(self, name: str) -> str:
        return self.sys.replica_status(self.fid).get(name, "-")

    def download(self) -> tuple[bytes, str]:
        data, _, served = wait_until(lambda: self.c.download(self.fid), 10, what="download")
        return data, served

    def close(self):
        self.sys.stop()


def drill_a(d: Drill) -> str:
    """Two holders forced offline: download still works from the third."""
    s = d.sys
    s.goto(10)
    s.demo(B, "offline")
    s.demo(C, "offline")
    data, served = d.download()
    assert data == d.data and s.name_of(served) == A, f"served by {served}"
    s.demo(B, "online")
    s.goto(15)
    s.demo(A, "offline")
    s.demo(C, "offline")
    data, served = d.download()
    assert data == d.data and s.name_of(served) == B, f"served by {served}"
    return "served by Lab-PC-A at 10:00 and by Hostel-Laptop-B at 15:00 with the other two off"


def drill_b(d: Drill) -> str:
    """Ransomware on the night host: corrupt → repaired onto the night spare (Old-Phone-F), full coverage."""
    s = d.sys
    s.goto(23)
    s.demo(C, "tamper")
    v = d.c.verify(d.fid)
    res = {s.name_of(h["provider_id"]): h["result"] for h in v["holders"]}
    assert res[C] == "fail", res
    assert d.status(C) == "corrupt"
    t = time.time()
    s.cycle_until(lambda: d.stored() == {A, B, F}, what="repair onto Old-Phone-F")
    s.cycle_until(lambda: d.status(C) == "removed", what="bad copy removed")
    cov = d.c.file(d.fid)["coverage"]["c1"]
    assert cov == 1.0, cov
    data, _ = d.download()
    assert data == d.data
    return f"tamper caught by verify; repaired onto Old-Phone-F in {time.time() - t:.1f} s; coverage 100%"


def drill_c(d: Drill) -> str:
    """Wiped disk on the evening host: lost → repaired."""
    s = d.sys
    s.goto(15)
    s.demo(B, "wipe")
    v = d.c.verify(d.fid)
    res = {s.name_of(h["provider_id"]): h["result"] for h in v["holders"]}
    assert res[B] == "fail", res
    assert d.status(B) == "lost"
    s.cycle_until(lambda: len(d.stored()) == 3 and B not in d.stored(), what="repair after wipe")
    new = (d.stored() - {A, C}).pop()
    cov = d.c.file(d.fid)["coverage"]
    return f"wipe caught; copy re-created on {new}; coverage now {cov['c1']:.0%} (no full evening spare exists)"


def drill_d(d: Drill) -> str:
    """A holder that promised to be on vanishes: suspect → lost → repaired; when it returns its copy is removed."""
    s = d.sys
    s.goto(10)
    s.demo(A, "offline")  # forced off during its morning shift
    t = time.time()
    wait_until(lambda: d.status(A) == "suspect", 25, what="suspect")
    t_suspect = time.time() - t
    assert s.provider(A)["status"] == "offline_unexpected"
    nxt = s.sim_now() + timedelta(hours=24)
    s.clock(sim_now=nxt.isoformat(), paused=True)  # same time next day: still missing, >12 sim hours
    wait_until(lambda: d.status(A) == "lost", 10, what="lost")
    s.cycle_until(lambda: len(d.stored()) == 3 and A not in d.stored(), what="repair after vanish")
    new = (d.stored() - {B, C}).pop()
    s.demo(A, "online")
    s.cycle_until(lambda: d.status(A) == "removed", hours=(10, 12), what="old copy removed after return")
    return f"suspect after {t_suspect:.1f} s, lost after 12 sim h, repaired onto {new}, old copy removed on return"


def drill_e(d: Drill) -> str:
    """Scheduled-off holders: one full simulated day, no penalties at all (the core idea)."""
    s = d.sys
    before = {p["name"]: p["reputation"] for p in s.providers()}
    s.clock(paused=False)
    time.sleep(26)  # 24 sim hours at speed 3600, plus margin
    s.clock(paused=True)
    failed = s.query("SELECT data_json FROM events WHERE type='replica.failed'")
    provs = s.query("SELECT name, audits_ok, audits_fail, reputation, unexpected_since_sim FROM providers")
    assert not failed, f"replica.failed events: {[r[0] for r in failed]}"
    for p in provs:
        assert p["audits_fail"] == 0, dict(p)
        assert p["unexpected_since_sim"] is None, dict(p)
        assert p["reputation"] >= before[p["name"]] - 1e-9, dict(p)
    assert d.stored() == {A, B, C}
    ok = sum(p["audits_ok"] for p in provs)
    return f"24 sim hours: 0 suspect, 0 failed audits, reputations never dropped ({ok} audits passed)"


def drill_f(d: Drill) -> str:
    """Graceful exit: copies re-homed, state exited, held pay released."""
    s = d.sys
    s.clock(paused=False)
    time.sleep(4)  # let the ledger accrue a few hours (held pay while vetting)
    s.goto(10)
    held_before = next(p["held_paise"] for p in s.providers() if p["name"] == A)
    r = s.http.post(f"/api/providers/{s.pid(A)}/exit", headers={"X-Provider-Token": s.token(A)})
    assert r.status_code == 200, r.text
    s.clock(paused=False)  # let the replacement host's shift come round
    wait_until(lambda: s.provider(A)["state"] == "exited", 130, what="exited")
    s.cycle_until(lambda: len(d.stored()) == 3 and A not in d.stored(), what="re-homed copies")
    rel = s.query("SELECT COALESCE(SUM(amount_paise),0) AS r FROM ledger WHERE kind='release' AND party_id=?",
                  (s.pid(A),))[0]["r"]
    assert held_before == 0 or rel > 0, (held_before, rel)
    assert s.provider(A)["held_paise"] == 0
    return f"copy moved to {(d.stored() - {B, C}).pop()}; held {held_before:.4f} paise released"


def drill_g(d: Drill) -> str:
    """Bit rot: caught by an audit, never served to the user."""
    s = d.sys
    s.goto(15)
    s.demo(B, "bitrot")
    # Bit rot hits ~2% of leaves (1 of this file's 20); each check samples 8 random leaves, so repeat a few.
    checks = 0
    for checks in range(1, 16):
        v = d.c.verify(d.fid)
        res = {s.name_of(h["provider_id"]): h["result"] for h in v["holders"]}
        if res[B] == "fail":
            break
    assert res[B] == "fail" and d.status(B) == "corrupt", res
    # B is the only holder on at 15:00 and its copy is bad: the safe answer is "no holder online", never bad bytes
    r = d.c.http.get(f"/api/files/{d.fid}/blob", headers=d.c._h())
    assert r.status_code == 503 or r.headers.get("X-Served-By") != s.pid(B), r.status_code
    s.goto(10)  # morning: Lab-PC-A has a good copy
    data, served = d.download()
    assert data == d.data and s.name_of(served) == A, served
    s.cycle_until(lambda: len(d.stored()) == 3 and B not in d.stored(), what="repair after bit rot")
    return (f"bit rot caught by spot-check #{checks}; bad copy never served (503 until a good holder was on); "
            "repaired")


def drill_h(d: Drill) -> str:
    """Coordinator restart: state persists and loops resume."""
    s = d.sys
    s.goto(10)
    audits_before = s.query("SELECT COUNT(*) AS n FROM audits")[0]["n"]
    s.stop_coordinator()
    s.start_coordinator()
    s.clock(paused=False)
    assert d.c.file(d.fid)["good_copies"] == 3
    wait_until(lambda: sum(p["status"] == "online" for p in s.providers()) >= 1, 15, what="hosts back online")
    wait_until(lambda: s.query("SELECT COUNT(*) AS n FROM audits")[0]["n"] > audits_before, 30, what="audits resume")
    data, _ = d.download()
    assert data == d.data
    with s.http.stream("GET", "/api/events") as r:  # the live stream replays events after a restart
        first = next(r.iter_lines())
    assert first.startswith("id: "), first
    return "files, hosts and copies survived the restart; audits resumed; event stream replays"


def drill_i(d: Drill) -> str:
    """Ledger: bills grow per sim hour; scheduled-off host earns; unexpectedly-off host doesn't."""
    s = d.sys
    s.goto(10)
    s.demo(A, "offline")
    wait_until(lambda: s.provider(A)["status"] == "offline_unexpected", 25, what="A unexpected")

    def money():
        summ = s.http.get("/api/ledger/summary").json()
        prov = {p["name"]: p["earned_paise"] + p["held_paise"] for p in summ["providers"]}
        return summ["platform"]["billed_paise"], prov

    billed0, p0 = money()
    s.clock(advance_sim_minutes=180)  # 10:00 → 13:00: A should be on but isn't; B and C are off by schedule
    time.sleep(2)
    billed1, p1 = money()
    assert billed1 > billed0, (billed0, billed1)
    assert p1[A] == p0[A], ("A earned while unexpectedly off", p0[A], p1[A])
    assert p1[B] > p0[B] and p1[C] > p0[C], ("scheduled-off hosts must still earn", p0, p1)
    return (f"3 sim hours: billed +{billed1 - billed0:.4f} paise; Hostel-Laptop-B (off by schedule) earned "
            f"+{p1[B] - p0[B]:.4f}; Lab-PC-A (vanished) earned 0")


DRILLS = {k[-1]: v for k, v in globals().items() if k.startswith("drill_")}


def main(argv: list[str]) -> int:
    chosen = [x.lower() for x in argv] or sorted(DRILLS)
    results = []
    for n, key in enumerate(chosen):
        fn = DRILLS[key]
        t = time.time()
        d = None
        try:
            d = Drill(n)
            msg = fn(d)
            results.append((key, True, f"{time.time() - t:5.1f}s  {msg}"))
        except Exception as e:  # noqa: BLE001
            results.append((key, False, f"{time.time() - t:5.1f}s  {type(e).__name__}: {e}"))
            traceback.print_exc()
        finally:
            if d:
                d.close()
        ok, txt = results[-1][1], results[-1][2]
        print(f"{'PASS' if ok else 'FAIL'}  drill {key}: {fn.__doc__.strip().splitlines()[0]}\n      {txt}", flush=True)
    passed = sum(ok for _, ok, _ in results)
    print(f"\n{passed}/{len(results)} drills passed")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
