"""Run on the SENDER laptop (device A): send every kind of file to the hosts over the LAN and get them back.

  python tests\\sender_check.py --server http://192.168.29.96:8000

Encrypts each file here, uploads it, waits until 3 hosts hold it, downloads it, decrypts it here and compares.
A real Windows program (whoami.exe) and scripts that would leave a canary file if they ever ran are included.
The host laptop then runs tests\\host_scan.py to prove it only holds ciphertext and ran nothing.
"""
from __future__ import annotations

import argparse
import hashlib
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from helpers import Client, unique  # noqa: E402
from safety_test import samples  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--server", required=True)
    ap.add_argument("--wait-min", type=float, default=8, help="how long to wait for 3 copies of every file")
    a = ap.parse_args()
    files = samples()
    c = Client(a.server)
    user = unique("sender")
    c.signup(user, "sender laptop test password")
    print(f"signed up as {user}; keys derived on this laptop")
    infos, t = {}, time.perf_counter()
    for name, data in files.items():
        infos[name] = c.upload(data, name)
        hs = ", ".join(h["name"] for h in infos[name]["holders"])
        print(f"  sent {name:<28} {len(data):>10,} B → {hs}")
    print(f"uploaded {len(files)} files ({sum(map(len, files.values())) / 1e6:.1f} MB) in "
          f"{time.perf_counter() - t:.1f} s")

    end = time.time() + a.wait_min * 60
    while time.time() < end:
        copies = {n: c.file(i["file_id"])["good_copies"] for n, i in infos.items()}
        if all(v >= 3 for v in copies.values()):
            break
        print(f"  waiting for the hosts' shifts: {sum(v >= 3 for v in copies.values())}/{len(files)} files have "
              f"3 copies", flush=True)
        time.sleep(15)
    copies = {n: c.file(i["file_id"])["good_copies"] for n, i in infos.items()}
    ok_copies = all(v >= 3 for v in copies.values())
    print(f"{'PASS' if ok_copies else 'FAIL'}  3 copies of every file on the hosts  {copies if not ok_copies else ''}")

    out = Path(tempfile.mkdtemp(prefix="bz-received-"))
    bad = []
    for name, data in files.items():
        for _ in range(20):  # a holder may be between shifts; retry for up to ~1 sim hour
            try:
                got, got_name, served = c.download(infos[name]["file_id"], infos[name]["enc_name"])
                break
            except RuntimeError:
                time.sleep(3)
        else:
            bad.append(f"{name} (no holder answered)")
            continue
        same = got == data and got_name == name
        print(f"  got back {name:<28} from {served:<18} sha256 {hashlib.sha256(got).hexdigest()[:16]}…  "
              f"{'identical' if same else 'DIFFERENT'}")
        if not same:
            bad.append(name)
        (out / got_name).write_bytes(got)
    print(f"{'PASS' if not bad else 'FAIL'}  every file came back byte-identical  {bad if bad else ''}")
    r = subprocess.run([str(out / "whoami.exe")], capture_output=True, text=True, timeout=30)
    print(f"{'PASS' if r.returncode == 0 else 'FAIL'}  the program still runs here on the sender when the user "
          f"runs it: {r.stdout.strip()}")
    print("\nNow on the host laptop: python tests\\host_scan.py")
    return 0 if ok_copies and not bad and r.returncode == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
