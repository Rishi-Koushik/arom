"""A host's address changes and the network follows it (D4 = MOBILE-BACKEND B1, CONTRACT-CHANGES #9).

  python tests\\address_test.py      (from ROOT; about a minute; ports 8480, 9481-9483 and 9489)

A Wi-Fi router (DHCP) can give a host laptop a new IP. One computer can't change its own IP, so here the host comes
back on another port instead: its old address is then dead (connection refused), just like an old IP. It comes back
with the default --advertise-host auto, so it works out its own address and sends it in its next heartbeat.

1. The coordinator takes the new address and announces it once (provider.moved); the host's provider.json keeps it.
2. It's morning, so the host's two partners (the evening and night hosts) are off: a download through the
   coordinator comes from the moved host, and the coordinator's spot-check reaches it at its new address.
3. The owner's saved location record catches up (provider.moved in /api/location-changes): a download straight
   from the host works at its new address, and its old address is dead.
4. Nobody else can move a host: a heartbeat without the host's token is refused (401).
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent))

from helpers import Client, System, unique, wait_until  # noqa: E402
from provider.agent import auto_host  # noqa: E402

RESULTS: list[bool] = []


def check(ok, what, detail=""):
    RESULTS.append(bool(ok))
    print(f"{'PASS' if ok else 'FAIL'}  {what}" + (f"  ({detail})" if detail else ""), flush=True)


def main() -> int:
    s = System(n_providers=3, speed=3600, port=8480, base_port=9480).start()
    try:
        c = Client(s.base)
        c.signup(unique("owner"), "address test password 7")
        data = os.urandom(200_000)
        s.goto(10)  # morning: Lab-PC-A is on; the evening and night hosts are off by schedule
        info = c.upload(data, "lecture-notes.pdf")
        fid = info["file_id"]
        s.cycle_until(lambda: c.file(fid)["good_copies"] == 3, what="3 stored copies")
        wait_until(lambda: not s.staged(fid), 10, what="staging cleanup")
        mover = "Lab-PC-A"
        mid = s.pid(mover)
        old_url = s.provider(mover)["url"]
        mark = c.location_changes()["last_id"]
        old_holders = [h for h in c.file(fid)["holders"] if h["provider_id"] == mid]
        check(old_holders and old_url == "http://127.0.0.1:9481", f"{mover} holds a copy, registered at {old_url}")

        # ---- the host's address changes: it comes back somewhere else and says so in its heartbeat
        s.goto(10, settle=2)
        proc = s.hosts[mover]
        proc.terminate()
        proc.wait(10)
        new_port = 9489
        s.hosts[mover] = s._spawn(f"{mover}-moved", [
            sys.executable, "-m", "provider", "--data-dir", str(s.tmp / "providers" / "p1"),
            "--port", str(new_port), "--heartbeat-s", "0.5"])
        want = f"http://{auto_host(s.base)}:{new_port}"

        def moves():
            return [x for x in c.location_changes(mark)["changes"] if x["type"] == "provider.moved"]
        try:
            wait_until(lambda: s.provider(mover)["url"] == want and moves(), 25, what="the new address")
        except TimeoutError as e:
            print(f"      {e}")
        check(s.provider(mover)["url"] == want, f"{mover} came back at {want}: its own heartbeat moved it",
              f"the network has {s.provider(mover)['url']}")
        mv = moves()
        check(len(mv) == 1 and mv[0]["data"]["url"] == want and mv[0]["data"]["previous_url"] == old_url,
              "the network announced the move once (provider.moved, with the old and new address)",
              json.dumps([x["data"] for x in mv]))
        ident = json.loads((s.tmp / "providers" / "p1" / "provider.json").read_text(encoding="utf-8"))
        check(ident["url"] == want and ident["port"] == new_port, "the host's provider.json keeps the new address",
              ident["url"])

        # ---- 2. through the coordinator: only the moved host is on, so it must be the one serving
        try:
            got, _, served = wait_until(lambda: c.download(fid, info["enc_name"]), 20, what="download")
        except TimeoutError as e:
            got, served = None, str(e)
        check(got == data and served == mid, "a download through the coordinator comes from the moved host",
              f"served by {s.name_of(served) if served == mid else served}")
        v = c.verify(fid)
        res = {h["name"]: h["result"] for h in v["holders"]}
        check(res.get(mover) == "pass", "the coordinator's spot-check reaches it at the new address", str(res))

        # ---- 3. straight from the host, with the owner's location record
        ch = c.location_changes(mark)
        rec = next((f for f in ch["files"] if f["file_id"] == fid), {})
        new_holders = [h for h in rec.get("holders", []) if h["provider_id"] == mid]
        check(new_holders and new_holders[0]["url"] == want,
              "the owner's location record gets the new address from /api/location-changes")
        try:
            got2, _, _ = c.download_direct(fid, new_holders, info["enc_name"], rec.get("sha256"))
        except RuntimeError as e:
            got2 = str(e)
        check(got2 == data, "a download straight from the host works at its new address")
        try:
            c.download_direct(fid, old_holders, info["enc_name"])
            dead = False
        except RuntimeError:
            dead = True
        check(dead, "its old address is dead: a record that never caught up would have failed")

        # ---- 4. nobody else can move it
        r = httpx.post(f"{s.base}/api/providers/{mid}/heartbeat", headers={"X-Provider-Token": "not-the-token"},
                       json={"url": "http://10.66.66.66:9489"})
        check(r.status_code == 401 and s.provider(mover)["url"] == want,
              "nobody else can move a host (a heartbeat without its token: 401)", f"HTTP {r.status_code}")
    finally:
        s.stop()
    print(f"\n{sum(RESULTS)}/{len(RESULTS)} checks passed")
    return 0 if all(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
