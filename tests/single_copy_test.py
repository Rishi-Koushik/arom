"""CONTRACT-CHANGES #14: one copy per file, placed on whichever host is on right now.

    python tests/single_copy_test.py

A coordinator with "replicas": 1 and "dynamic_placement": true, two main hosts on the relay (Home-Laptop and
Phone) and one standby host (Cloud-Standby, BZ_STANDBY_HOSTS). Checks:
  1. laptop on, phone off   -> a new file gets exactly one copy, on the laptop
  2. laptop off, phone on   -> a new file goes to the phone (the host that is on), not to the laptop
  3. both off               -> a new file goes to the standby host
  4. laptop back            -> that file moves from the standby to the laptop; the standby's copy is removed
  5. laptop off for longer than lost_after, then back -> its "lost" copy is checked again and counts as stored
"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from helpers import Client, System, unique, wait_until  # noqa: E402

LAPTOP, PHONE, STANDBY = "Home-Laptop", "Phone", "Cloud-Standby"
RESULTS: list[bool] = []


def check(ok, what, detail=""):
    RESULTS.append(bool(ok))
    print(f"{'PASS' if ok else 'FAIL'}  {what}" + (f"  ({detail})" if detail else ""))


def spawn_host(s: System, name: str, port: int, folder: str, relay: bool):
    return s._spawn(name, [
        sys.executable, "-m", "provider", "--coordinator", s.base, "--port", str(port),
        "--data-dir", str(s.tmp / "providers" / folder), "--name", name, "--owner", name, "--device", "laptop",
        "--capacity-gb", "1", "--schedule", "always", "--advertise-host", "relay" if relay else "127.0.0.1",
        "--heartbeat-s", "1", "--yes"])


def stop_host(s: System, name: str) -> None:
    p = s.hosts.pop(name)
    p.terminate()
    p.wait(10)


def reps(c: Client, fid: str) -> dict[str, str]:
    return {r["name"]: r["status"] for r in c.file(fid).get("replicas", [])}


def stored(c: Client, fid: str) -> set[str]:
    return {n for n, st in reps(c, fid).items() if st == "stored"}


def main() -> int:
    s = System(n_providers=0, speed=60, port=8690, base_port=9690,
               extra_config={"replicas": 1, "dynamic_placement": True,
                             "liveness": {"heartbeat_interval_s": 1, "grace_s": 4, "boundary_grace_sim_min": 15,
                                          "lost_after_sim_h": 0.2}})
    s.env["BZ_STANDBY_HOSTS"] = STANDBY
    s.start()
    ports = {LAPTOP: (9691, "laptop", True), PHONE: (9692, "phone", True), STANDBY: (9693, "standby", False)}

    def up(name):
        port, folder, relay = ports[name]
        s.hosts[name] = spawn_host(s, name, port, folder, relay)
        wait_until(lambda: name in {p["name"] for p in s.providers()} and s.provider(name)["status"] == "online",
                   40, what=f"{name} online")

    def down(name):
        stop_host(s, name)
        wait_until(lambda: s.provider(name)["status"].startswith("offline"), 40, what=f"{name} offline")

    try:
        up(LAPTOP)
        up(STANDBY)
        c = Client(s.base)
        c.signup(unique("one"), "single copy password 7")

        # 1. laptop on, phone not even joined yet
        d1 = os.urandom(120_000)
        f1 = c.upload(d1, "one.jpg")["file_id"]
        got = wait_until(lambda: stored(c, f1) or None, 20, what="a stored copy")
        check(got == {LAPTOP} and len(reps(c, f1)) == 1 and c.file(f1)["status"] == "stored",
              "laptop on: exactly one copy, on the laptop (standby untouched), file healthy",
              f"{reps(c, f1)}, status {c.file(f1)['status']}")

        # 2. laptop off, phone on: the host that is on gets it
        up(PHONE)
        down(LAPTOP)
        d2 = os.urandom(90_000)
        f2 = c.upload(d2, "two.pdf")["file_id"]
        got = wait_until(lambda: stored(c, f2) or None, 20, what="a stored copy")
        check(got == {PHONE} and LAPTOP not in reps(c, f2), "laptop off: the new file goes to the phone, which is on",
              str(reps(c, f2)))

        # 3. both off: the standby stands in
        down(PHONE)
        d3 = os.urandom(70_000)
        f3 = c.upload(d3, "three.txt")["file_id"]
        got = wait_until(lambda: stored(c, f3) or None, 20, what="a stored copy")
        check(got == {STANDBY}, "no main host on: the new file goes to the standby host", str(reps(c, f3)))
        data, _, served = c.download(f3)
        check(data == d3, "it downloads from the standby", s.name_of(served) if served not in ("staging", None) else str(served))

        # 4. laptop back: the copy moves off the standby
        up(LAPTOP)
        try:
            wait_until(lambda: stored(c, f3) == {LAPTOP} and STANDBY not in
                       {n for n, st in reps(c, f3).items() if st in ("pending", "stored", "suspect")}, 40,
                       what="copy moved to the laptop")
            moved = True
        except TimeoutError:
            moved = False
        check(moved, "laptop back: the file moves from the standby to the laptop", str(reps(c, f3)))
        sb_dir = s.tmp / "providers" / "standby" / "replicas"
        try:
            wait_until(lambda: not (sb_dir / f"{f3}.bz1").exists(), 20, what="standby copy deleted")
            gone = True
        except TimeoutError:
            gone = False
        check(gone, "the standby host's copy is deleted from its disk")
        data, _, served = c.download(f3)
        check(data == d3 and s.name_of(served) == LAPTOP, "and it downloads from the laptop",
              s.name_of(served) if served not in ("staging", None) else str(served))

        # 5. laptop away long enough for its copies to count as lost, then back
        down(LAPTOP)
        try:
            wait_until(lambda: reps(c, f1).get(LAPTOP) == "lost", 60, what="copy marked lost")
            lost = True
        except TimeoutError:
            lost = False
        check(lost, "laptop away too long: its copy is marked lost", str(reps(c, f1)))
        up(LAPTOP)
        try:
            wait_until(lambda: stored(c, f1) == {LAPTOP}, 40, what="lost copy re-checked")
            back = True
        except TimeoutError:
            back = False
        check(back, "laptop back: the 'lost' copy passes a check and counts again", str(reps(c, f1)))
        data, _, _ = c.download(f1)
        check(data == d1, "the file downloads intact")
    finally:
        s.stop()
    print(f"\n{sum(RESULTS)}/{len(RESULTS)} checks passed")
    return 0 if all(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
