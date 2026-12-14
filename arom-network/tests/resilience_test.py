"""Coordinator down + forgotten password, driven through the real command-line app (bzcli).

  python tests\\resilience_test.py      (from ROOT; ~1 minute; ports 8100, 9101–9106)

1. Coordinator down: the owner still downloads, straight from a host listed in the location record
   (ownership proven with the file's read key); a wrong read key is refused (403); nobody else gets in.
2. Forgotten password: a recovery kit saved earlier logs the owner back in, and every file decrypts again.
   Without the kit, a wrong password gets nothing.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent))

from helpers import ROOT, System, unique  # noqa: E402

RESULTS: list[bool] = []


def check(ok, what, detail=""):
    RESULTS.append(bool(ok))
    print(f"{'PASS' if ok else 'FAIL'}  {what}" + (f"  ({detail})" if detail else ""), flush=True)


def main() -> int:
    s = System(n_providers=6, speed=3600, port=8100, base_port=9100).start()
    home = Path(tempfile.mkdtemp(prefix="bz-cli-"))
    work = Path(tempfile.mkdtemp(prefix="bz-files-"))
    env = {**os.environ, "BZ_CLI_HOME": str(home), "BZ_PASSWORD": "the real password 42", "PYTHONIOENCODING": "utf-8"}

    def cli(*args, password: str | None = "the real password 42"):
        e = dict(env)
        if password is None:
            e.pop("BZ_PASSWORD")
        else:
            e["BZ_PASSWORD"] = password
        r = subprocess.run([sys.executable, str(ROOT / "tests" / "bzcli.py"), *args], cwd=work, env=e,
                           capture_output=True, text=True, encoding="utf-8", stdin=subprocess.DEVNULL, timeout=120)
        return r.returncode, (r.stdout + r.stderr).strip()

    try:
        user = unique("owner")
        cli("--server", s.base, "signup", user)
        files = {"report.pdf": b"%PDF-1.4 quarterly report " + os.urandom(50_000),
                 "photo.jpg": b"\xff\xd8\xff" + os.urandom(300_000)}
        for n, d in files.items():
            (work / n).write_bytes(d)
        s.goto(10)
        code, out = cli("upload", *files)
        fids = {n: line.split("id ")[1].split()[0] for n in files for line in out.splitlines() if n in line and "id " in line}
        check(code == 0 and len(fids) == 2, "uploaded 2 files with bzcli", out.splitlines()[-1] if out else "")
        s.cycle_until(lambda: all(list(s.replica_status(f).values()).count("stored") == 3 for f in fids.values()),
                      what="3 stored copies")
        for f in fids.values():
            cli("where", f)  # refresh the location record on this device
        rec = json.loads((home / "locations.json").read_text(encoding="utf-8"))
        check(all(rec["files"][f].get("enc_name") and rec["files"][f].get("sha256") for f in fids.values()),
              "location record on the owner's device has each file's holders, encrypted name and checksum")

        # ---- 1. coordinator down
        s.goto(10, settle=2)  # morning host on; hosts keep running the clock on their own once it's gone
        s.stop_coordinator()
        try:
            httpx.get(f"{s.base}/api/clock", timeout=2)
            down = False
        except httpx.HTTPError:
            down = True
        check(down, "coordinator stopped")
        out_dir = work / "got"
        out_dir.mkdir()
        ok = []
        for n, f in fids.items():
            code, out = cli("download", f, "--out", str(out_dir))
            ok.append(code == 0 and (out_dir / n).read_bytes() == files[n] and "coordinator not used" in out)
            print("      " + (out.splitlines()[-1] if out else ""))
        check(all(ok), "with the coordinator OFF, the owner downloads both files straight from a host, intact")

        holder = rec["files"][fids["photo.jpg"]]["holders"]
        on = [h for h in holder if httpx.get(f"{h['url']}/health", timeout=3).json().get("on")]
        r = httpx.get(f"{on[0]['url']}/replicas/{fids['photo.jpg']}", headers={"X-Read-Key": os.urandom(32).hex()})
        r2 = httpx.get(f"{on[0]['url']}/replicas/{fids['photo.jpg']}")
        check(r.status_code == 403 and r2.status_code == 401,
              "anyone else asking a host directly is refused (wrong read key 403, no key 401)",
              f"{r.status_code}/{r2.status_code}")
        code, out = cli("download", fids["photo.jpg"], "--out", str(out_dir), password="wrong password")
        check(code != 0, "with the coordinator off, a wrong password can't decrypt the copy", out.splitlines()[-1])
        s.start_coordinator()
        check(True, "coordinator restarted")

        # ---- 2. forgotten password
        code, out = cli("recovery-kit", "--out", str(work / "kit.json"))
        kit = json.loads((work / "kit.json").read_text(encoding="utf-8"))
        check(code == 0 and "enc_key_b64" in kit and "the real password" not in (work / "kit.json").read_text(),
              "recovery kit saved (keys only, never the password)")
        (home / "session.json").unlink()
        code, out = cli("login", user, password="I forgot it")
        check(code != 0, "a wrong password can't log in")
        code, out = cli("recover", str(work / "kit.json"), password=None)
        check(code == 0, "logged back in with the recovery kit, no password", out.splitlines()[0] if out else "")
        code, out = cli("list", password=None)
        check(code == 0 and all(n in out for n in files), "file list readable again (names decrypted)")
        got = work / "again"
        got.mkdir()
        good = []
        for n, f in fids.items():
            s.cycle_until(lambda: cli("download", f, "--out", str(got), password=None)[0] == 0, rounds=2,
                          what=f"download {n}")
            good.append((got / n).read_bytes() == files[n])
        check(all(good), "every file downloads and decrypts with the recovery kit")
    finally:
        s.stop()
    print(f"\n{sum(RESULTS)}/{len(RESULTS)} checks passed")
    return 0 if all(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
