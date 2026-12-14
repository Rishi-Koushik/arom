"""Run on the HOST laptop (B) after tests\\sender_check.py: prove B only holds ciphertext and ran nothing.

  python tests\\host_scan.py [--data data]

Scans every host folder under data\\providers plus the coordinator's data: copies must be <id>.bz1/.leaves,
start with the BZ1 header, look random, and contain none of the sender's markers or file names. Then checks
that no host process has started a child process.
"""
from __future__ import annotations

import argparse
import math
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def entropy(data: bytes) -> float:
    n = len(data)
    return -sum(c / n * math.log2(c / n) for c in Counter(data).values()) if n else 0.0
NAMES = ["notes.txt", "config.json", "table.csv", "page.html", "photo.png", "scan.pdf", "résumé final (v2).docx",
         "archive.zip", "song.mp3", "movie-clip.mp4", "whoami.exe", "run_me.bat", "run_me.ps1", "run_me.py",
         "install.msi.txt.exe"]
NEEDLES = [re.compile(rb"BZMARK-[a-z0-9]+-7f3a"), re.compile(rb"This program cannot be run in DOS mode")] + \
          [re.compile(re.escape(n.encode("utf-8"))) for n in NAMES]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(ROOT / "data"))
    data = Path(ap.parse_args().data)
    blobs, problems = 0, []
    for p in data.rglob("*"):
        if not p.is_file() or p.suffix == ".pem":
            continue
        content = p.read_bytes()
        rel = p.relative_to(data)
        if p.parent.name == "replicas":
            if not re.fullmatch(r"[0-9a-f]{32}\.(bz1|leaves|read)", p.name):
                problems.append(f"unexpected file {rel}")
            if p.suffix == ".bz1":
                blobs += 1
                if content[:4] != b"BZ1\x00":
                    problems.append(f"{rel} is not a BZ1 container")
                if len(content) > 8192 and entropy(content[32:]) < 7.9:
                    problems.append(f"{rel} doesn't look encrypted")
        for n in NEEDLES:
            if n.search(content) or n.search(str(rel).encode("utf-8")):
                problems.append(f"{rel} contains {n.pattern[:40]!r}")
    print(f"{'PASS' if blobs else 'FAIL'}  {blobs} encrypted copies found under {data}")
    print(f"{'PASS' if not problems else 'FAIL'}  only ciphertext, no plaintext / markers / file names / programs"
          + ("".join(f"\n      {x}" for x in problems[:20])))

    ps = ("Get-CimInstance Win32_Process | Where-Object { $_.Name -eq 'python.exe' -and $_.CommandLine -like '*-m provider*' } | ForEach-Object { "
          "$h = $_.ProcessId; $k = @(Get-CimInstance Win32_Process -Filter \"ParentProcessId=$h\" | "
          "Where-Object { $_.Name -ne 'conhost.exe' } | ForEach-Object { $_.Name }); "
          "'{0} children: {1}' -f $h, ($k -join ',') }")
    out = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True).stdout
    lines = [ln for ln in out.splitlines() if ln.strip()]
    kids = [ln for ln in lines if not ln.rstrip().endswith("children:")]
    print(f"{'PASS' if lines and not kids else 'FAIL'}  {len(lines)} host processes running, none started any "
          f"program" + ("".join(f"\n      {x}" for x in kids)))
    return 0 if blobs and not problems and lines and not kids else 1


if __name__ == "__main__":
    sys.exit(main())
