"""Real-time mode ("demo_mode": false): the system clock is the real IST time, it ticks 1 s per second, and every host
is on/off according to the actual time of day.

  python tests\\realtime_test.py       (ports 8400, 9401–9406; ~30 s)
For a real deployment set "demo_mode": false in config.json (speed is then forced to 1).
"""
from __future__ import annotations

import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from helpers import ROOT, System, wait_until  # noqa: E402

sys.path.insert(0, str(ROOT))
from placement import is_online  # noqa: E402
from shared.clock import IST  # noqa: E402

RESULTS: list[bool] = []


def check(ok, what, detail=""):
    RESULTS.append(bool(ok))
    print(f"{'PASS' if ok else 'FAIL'}  {what}" + (f"  ({detail})" if detail else ""), flush=True)


def main() -> int:
    s = System(n_providers=6, speed=1, port=8400, base_port=9400, extra_config={"demo_mode": False}).start()
    try:
        clock = s.http.get("/api/clock").json()
        sim = datetime.fromisoformat(clock["sim_now"])
        real = datetime.now(IST)
        check(clock["speed"] == 1 and abs((sim - real).total_seconds()) < 5,
              "clock speed 1 = real IST time", f"system {sim:%H:%M:%S}, real {real:%H:%M:%S}")
        t0 = s.sim_now()
        time.sleep(10)
        dt = (s.sim_now() - t0).total_seconds()
        check(8.5 <= dt <= 11.5, "clock ticks one second per real second", f"{dt:.1f} s in 10 s")

        def states_match():
            now = s.sim_now()
            wrong = []
            for p in s.providers():
                want = bool(is_online(p["schedule"], now))
                got = p["status"] == "online"
                if want != got:
                    wrong.append(f"{p['name']} should be {'on' if want else 'off'} but is {p['status']}")
            return wrong
        wrong = []
        try:
            wait_until(lambda: not (wrong := states_match()) or None, 20, what="host states")  # noqa: F841
        except TimeoutError:
            wrong = states_match()
        now = s.sim_now()
        on = [p["name"] for p in s.providers() if p["status"] == "online"]
        check(not wrong, f"every host is on/off by the real time of day ({now:%a %H:%M} IST)",
              "; ".join(wrong) if wrong else f"on now: {', '.join(on) or 'none'}")
    finally:
        s.stop()
    print(f"\n{sum(RESULTS)}/{len(RESULTS)} checks passed")
    return 0 if all(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
