"""HTTPS over the LAN address: coordinator with a self-signed certificate, hosts with --insecure-tls,
bzcli with --insecure. Proves login tokens and uploads travel encrypted, and plain HTTP gets nothing.

  python tests\\https_test.py [--ip 192.168.29.96]    (ports 8300, 9301–9303; its own temp data folder)
"""
from __future__ import annotations

import argparse
import json
import os
import socket
import ssl
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent))

from helpers import ROOT, wait_until  # noqa: E402
from launcher.main import PROFILES, make_cert  # noqa: E402

RESULTS: list[bool] = []


def check(ok, what, detail=""):
    RESULTS.append(bool(ok))
    print(f"{'PASS' if ok else 'FAIL'}  {what}" + (f"  ({detail})" if detail else ""), flush=True)


def lan_ip() -> str:
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("192.168.0.1", 9))
        return s.getsockname()[0]
    finally:
        s.close()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ip", default=None)
    ip = ap.parse_args().ip or lan_ip()
    tmp = Path(tempfile.mkdtemp(prefix="bz-https-"))
    cfg = tmp / "cfg.json"
    cfg.write_text(json.dumps({"data_dir": str(tmp / "data"), "clock": {"speed": 3600}}), encoding="utf-8")
    env = {**os.environ, "BZ_CONFIG": str(cfg), "PYTHONUNBUFFERED": "1", "PYTHONIOENCODING": "utf-8",
           "BZ_CLI_HOME": str(tmp / "cli"), "BZ_PASSWORD": "https test password"}
    cert, key = make_cert(tmp / "tls", ip)
    base = f"https://{ip}:8300"
    procs, logs = [], []

    def spawn(name, cmd):
        log = open(tmp / f"{name}.log", "wb")
        logs.append(log)
        procs.append(subprocess.Popen(cmd, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT,
                                      creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)))

    try:
        spawn("coordinator", [sys.executable, "-m", "coordinator", "--host", "0.0.0.0", "--port", "8300",
                              "--ssl-certfile", str(cert), "--ssl-keyfile", str(key)])
        wait_until(lambda: httpx.get(f"{base}/api/clock", verify=False, timeout=2).status_code == 200, 25,
                   what="https coordinator")
        for i, p in enumerate(PROFILES[:3], 1):
            spawn(p["name"], [sys.executable, "-m", "provider", "--coordinator", base, "--insecure-tls",
                              "--port", str(9300 + i), "--data-dir", str(tmp / f"p{i}"), "--name", p["name"],
                              "--owner", p["owner"], "--device", p["device"], "--capacity-gb", "1",
                              "--schedule", p["schedule"], "--advertise-host", ip, "--yes"])
        wait_until(lambda: len(httpx.get(f"{base}/api/providers", verify=False).json()["providers"]) == 3, 30,
                   what="3 hosts over https")
        check(True, f"coordinator on {base} with a self-signed certificate; 3 hosts registered over HTTPS")

        try:
            httpx.get(f"http://{ip}:8300/api/clock", timeout=3)
            plain = "answered"
        except httpx.HTTPError as e:
            plain = type(e).__name__
        check(plain != "answered", "plain HTTP on the same port gets nothing", plain)

        ctx = ssl.create_default_context()
        try:
            httpx.get(f"{base}/api/clock", verify=ctx, timeout=3)
            strict = "trusted"
        except httpx.HTTPError as e:
            strict = type(e).__name__
        check(strict != "trusted", "a client that checks certificates notices it's self-signed (opt-in --insecure)",
              strict)
        pinned = httpx.get(f"{base}/api/clock", verify=ssl.create_default_context(cafile=str(cert)), timeout=3)
        check(pinned.status_code == 200, "trusting the coordinator's own certificate file works (no --insecure)")

        def cli(*a):
            r = subprocess.run([sys.executable, str(ROOT / "tests" / "bzcli.py"), "--insecure", *a], cwd=tmp,
                               env=env, capture_output=True, text=True, encoding="utf-8", timeout=120)
            return r.returncode, (r.stdout + r.stderr).strip()

        code, out = cli("--server", base, "signup", "tls-user")
        check(code == 0, "signup over HTTPS", out.splitlines()[0] if out else "")
        data = os.urandom(200_000)
        (tmp / "secret.bin").write_bytes(data)
        code, out = cli("upload", str(tmp / "secret.bin"))
        fid = out.split("id ")[1].split()[0] if code == 0 else ""
        check(code == 0, "upload over HTTPS")
        httpx.post(f"{base}/api/clock", json={"paused": False}, verify=False)
        got = tmp / "got"
        got.mkdir()
        end = time.time() + 120
        while time.time() < end and not (got / "secret.bin").exists():
            cli("download", fid, "--out", str(got))
            time.sleep(2)
        check((got / "secret.bin").exists() and (got / "secret.bin").read_bytes() == data,
              "download over HTTPS, byte-identical")
    finally:
        for p in procs:
            if p.poll() is None:
                p.terminate()
        for p in procs:
            try:
                p.wait(10)
            except subprocess.TimeoutExpired:
                p.kill()
        for log in logs:
            log.close()
    print(f"\n{sum(RESULTS)}/{len(RESULTS)} checks passed")
    return 0 if all(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
