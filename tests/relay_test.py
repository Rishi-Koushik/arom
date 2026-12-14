"""Hosts on any Wi-Fi (relay, CONTRACT-CHANGES #11) and a standby host (CONTRACT-CHANGES #12), end to end.

  python tests\\relay_test.py      (from ROOT; about 2 minutes; ports 8490, 9491-9492)

Real coordinator + two real host agents (separate processes), a Python client as the app:
- "Home-Laptop" runs with --advertise-host relay: it listens on 127.0.0.1 only and fetches its work over its own
  outbound connection, like a laptop on home Wi-Fi or a phone on mobile data.
- "Cloud-Standby" is a direct host named in BZ_STANDBY_HOSTS, like the Oracle host: it only takes copies while no
  other host is on, and only serves when no other holder can.

1. The relay host registers as relay://<id>; copies reach it, audits get answers in time, downloads come from it.
2. While the laptop is on, the standby host gets nothing.
3. Laptop off: downloads don't hang on it; new uploads go to the standby; older files are copied to the standby.
4. Laptop back: copies it missed reach it, and downloads come from it again (not the standby).
5. The relay can't be used by anyone else: wrong token 401; a direct host can't poll (409).
"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent))

from helpers import Client, System, unique, wait_until  # noqa: E402

RESULTS: list[bool] = []
LAPTOP, STANDBY = "Home-Laptop", "Cloud-Standby"


def check(ok, what, detail=""):
    RESULTS.append(bool(ok))
    print(f"{'PASS' if ok else 'FAIL'}  {what}" + (f"  ({detail})" if detail else ""), flush=True)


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


def holders(c: Client, fid: str, status: str = "stored") -> set[str]:
    return {r["name"] for r in c.file(fid).get("replicas", []) if r["status"] == status}


def main() -> int:
    s = System(n_providers=0, speed=60, port=8490, base_port=9490)
    s.env["BZ_STANDBY_HOSTS"] = STANDBY
    s.start()
    try:
        s.hosts[LAPTOP] = spawn_host(s, LAPTOP, 9491, "laptop", relay=True)
        s.hosts[STANDBY] = spawn_host(s, STANDBY, 9492, "standby", relay=False)
        wait_until(lambda: {LAPTOP, STANDBY} <= {p["name"] for p in s.providers()}, 25, what="hosts to register")
        wait_until(lambda: all(s.provider(n)["status"] == "online" for n in (LAPTOP, STANDBY)), 25,
                   what="both hosts online")
        lap, sb = s.provider(LAPTOP), s.provider(STANDBY)
        check(lap["url"] == f"relay://{lap['provider_id']}" and lap["link"] == "relay" and not lap["standby"],
              "the laptop registered through the relay (no address of its own)", lap["url"])
        check(sb["link"] == "direct" and sb["standby"], "the standby host is marked standby", sb["url"])

        c = Client(s.base)
        c.signup(unique("relay"), "relay test password 7")

        # ---- 1 + 2. laptop on: everything goes to and comes from the laptop, through the relay
        d1 = os.urandom(300_000)
        f1 = c.upload(d1, "photo.jpg")["file_id"]
        got = wait_until(lambda: holders(c, f1) or None, 20, what="a stored copy")
        check(got == {LAPTOP}, "upload with the laptop on: stored on the laptop only (standby untouched)",
              f"stored {sorted(got)}, pending {sorted(holders(c, f1, 'pending'))}")
        data, _, served = c.download(f1)
        check(data == d1 and served == lap["provider_id"], "download comes from the laptop through the relay",
              s.name_of(served) if served not in ("staging", None) else str(served))
        v = c.verify(f1)
        res = {h["name"]: h["result"] for h in v["holders"]}
        lat = {h["name"]: h.get("latency_ms") for h in v["holders"]}
        check(res.get(LAPTOP) == "pass", "the network's spot-check reaches the laptop through the relay in time",
              f"{res} {lat} ms")
        big = os.urandom(8_000_000)
        t0 = time.time()
        fb = c.upload(big, "video.mp4")["file_id"]
        wait_until(lambda: LAPTOP in holders(c, fb), 60, what="the big copy")
        got_big = c.download(fb)[0]
        check(got_big == big, "an 8 MB file goes to the laptop and back intact", f"{time.time() - t0:.1f}s")

        # ---- 3. laptop off: the standby takes over
        stop_host(s, LAPTOP)
        wait_until(lambda: s.provider(LAPTOP)["status"].startswith("offline"), 30, what="laptop offline")
        check(True, "laptop stopped: the network marks it offline", s.provider(LAPTOP)["status"])
        t0 = time.time()
        data, _, served = c.download(f1)
        took = time.time() - t0
        check(data == d1 and took < 10, "download right after the laptop went off doesn't hang on it",
              f"{took:.1f}s, served by {s.name_of(served) if served not in ('staging', None) else served}")
        d2 = os.urandom(200_000)
        f2 = c.upload(d2, "while-off.pdf")["file_id"]
        got2 = holders(c, f2)
        check(STANDBY in got2 and LAPTOP not in got2, "upload with the laptop off: stored on the standby host",
              f"stored {sorted(got2)}, pending {sorted(holders(c, f2, 'pending'))}")
        data, _, served = c.download(f2)
        check(data == d2 and served == sb["provider_id"], "it downloads from the standby host",
              s.name_of(served) if served not in ("staging", None) else str(served))
        try:
            wait_until(lambda: STANDBY in holders(c, f1), 30, what="older file copied to the standby")
            moved = True
        except TimeoutError:
            moved = False
        check(moved, "files that were only on the laptop are copied to the standby host",
              str(sorted(holders(c, f1))))

        # ---- 4. laptop back: it gets what it missed and serves again
        s.hosts[LAPTOP] = spawn_host(s, LAPTOP, 9491, "laptop", relay=True)
        wait_until(lambda: s.provider(LAPTOP)["status"] == "online", 30, what="laptop back online")
        check(s.provider(LAPTOP)["url"] == lap["url"], "laptop back online (same host, same relay address)")
        try:
            wait_until(lambda: LAPTOP in holders(c, f2), 40, what="missed copy delivered")
            back = True
        except TimeoutError:
            back = False
        check(back, "the file uploaded while it was off reaches the laptop", str(sorted(holders(c, f2))))
        data, _, served = c.download(f2)
        check(data == d2 and served == lap["provider_id"], "downloads come from the laptop again, not the standby",
              s.name_of(served) if served not in ("staging", None) else str(served))
        d3 = os.urandom(100_000)
        f3 = c.upload(d3, "after.txt")["file_id"]
        got3 = wait_until(lambda: holders(c, f3) or None, 20, what="a stored copy")
        check(got3 == {LAPTOP} and not holders(c, f3, "pending"),
              "new uploads go to the laptop only again", f"{sorted(got3)}")

        # ---- 4b. a burst of spot-checks while copies are moving (14 Dec 2026: a host coming back online got its
        #      missed copies and a burst of checks at once; the checks queued behind the copies, timed out and the
        #      host was suspended). Every check must pass, and the host must stay trusted.
        from concurrent.futures import ThreadPoolExecutor
        ids = [f1, f2, f3, fb]
        with ThreadPoolExecutor(max_workers=24) as ex:
            moving = [ex.submit(c.upload, os.urandom(6_000_000), f"burst-{i}.mp4") for i in range(2)]
            time.sleep(0.3)
            checks = [ex.submit(c.verify, ids[i % len(ids)]) for i in range(20)]
            results = [h["result"] for fut in checks for h in fut.result()["holders"] if h["name"] == LAPTOP]
            for m in moving:
                m.result()
        lp_after = s.provider(LAPTOP)
        check(results and all(r == "pass" for r in results) and lp_after["state"] != "suspended",
              "20 spot-checks at once while copies move: all pass, the host stays trusted",
              f"{results.count('pass')}/{len(results)} pass, state {lp_after['state']}")

        # ---- 5. nobody else can use the relay
        lp = s.provider(LAPTOP)["provider_id"]
        r = httpx.post(f"{s.base}/api/providers/{lp}/relay/poll?wait=0", headers={"X-Provider-Token": "nope"})
        check(r.status_code == 401, "relay poll with a wrong token: 401", f"HTTP {r.status_code}")
        r = httpx.post(f"{s.base}/api/providers/{sb['provider_id']}/relay/poll?wait=0",
                       headers={"X-Provider-Token": s_token(s, "standby")})
        check(r.status_code == 409, "a direct host can't poll the relay (409 NOT_RELAY)", f"HTTP {r.status_code}")
        r = httpx.post(f"{s.base}/api/providers/{lp}/relay/not-a-task/result", content=b"x",
                       headers={"X-Provider-Token": s_token(s, "laptop"), "X-Relay-Status": "200"})
        check(r.status_code == 404, "an answer for a task that doesn't exist: 404", f"HTTP {r.status_code}")
    finally:
        s.stop()
    print(f"\n{sum(RESULTS)}/{len(RESULTS)} checks passed")
    return 0 if all(RESULTS) else 1


def s_token(s: System, folder: str) -> str:
    import json
    return json.loads((s.tmp / "providers" / folder / "provider.json").read_text(encoding="utf-8"))["provider_token"]


if __name__ == "__main__":
    sys.exit(main())
