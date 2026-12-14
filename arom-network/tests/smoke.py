"""Smoke test: `python run.py` really starts everything and Ctrl+Break stops everything.

python tests\\smoke.py      (uses port 8000 and 9001–9006 and ROOT/data, like the real demo)
"""
from __future__ import annotations

import os
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import httpx  # noqa: E402

from helpers import ROOT, wait_until  # noqa: E402

IS_WIN = os.name == "nt"
PORTS = [8000, *range(9001, 9007)]


def listening(port: int) -> bool:
    with socket.socket() as s:
        s.settimeout(0.3)
        return s.connect_ex(("127.0.0.1", port)) == 0


def main() -> int:
    busy = [p for p in PORTS if listening(p)]
    if busy:
        print(f"FAIL ports already in use: {busy} (stop the running demo first)")
        return 1
    flags = subprocess.CREATE_NEW_PROCESS_GROUP if IS_WIN else 0
    t0 = time.time()
    proc = subprocess.Popen([sys.executable, "run.py", "--providers", "6", "--speed", "3600", "--no-browser"],
                            cwd=ROOT, creationflags=flags, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            start_new_session=not IS_WIN)
    ok = True
    try:
        http = httpx.Client(base_url="http://127.0.0.1:8000", timeout=5)
        wait_until(lambda: len(http.get("/api/providers").json()["providers"]) >= 6, 40, what="6 hosts")
        print(f"PASS 6 hosts registered {time.time() - t0:.1f} s after `python run.py`")
        clock = http.get("/api/clock").json()
        assert clock["speed"] == 3600, clock
        presets = http.get("/api/presets").json()
        assert {"always", "morning", "evening", "night", "office", "student", "lab"} <= set(presets)
        net = http.get("/api/network").json()
        assert set(net) == {"clock", "providers", "files", "counters"}
        status = http.get("/api/status").json()["modules"]
        assert status["placement"] and status["integrity"] and status["ledger"] and status["merkle"], status
        print(f"PASS /api/clock, /api/presets, /api/network, /api/status (modules: {status})")
    except Exception as e:  # noqa: BLE001
        ok = False
        print(f"FAIL {type(e).__name__}: {e}")
    finally:
        if IS_WIN:
            proc.send_signal(signal.CTRL_BREAK_EVENT)
        else:
            os.killpg(proc.pid, signal.SIGINT)
        try:
            out, _ = proc.communicate(timeout=20)
        except subprocess.TimeoutExpired:
            proc.kill()
            out, _ = proc.communicate()
            ok = False
            print("FAIL run.py didn't stop within 20 s")
    time.sleep(1)
    left = [p for p in PORTS if listening(p)]
    if left:
        ok = False
        print(f"FAIL still listening after shutdown: {left}")
    else:
        print("PASS clean shutdown: nothing left listening on 8000, 9001–9006")
    if not ok:
        print(out.decode(errors="replace")[-2000:])
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
