#!/usr/bin/env python3
"""Nightly backup of the AROM network's data (INTERNET-PLAN.md I9). Standard library only.

Runs as the `arom` user from arom-backup.timer. Each run writes one archive to /var/backups/arom/:
  coordinator.db   a consistent copy made with SQLite's backup API (safe while the network is running)
  receipt_key.pem  the key that signs storage receipts
  staging/         uploads that don't have their 3 copies yet
Archives older than KEEP_DAYS are deleted. The backups stay on the same VM: they protect against a broken
database or a bad change, not against losing the VM (see ORACLE-SETUP.md §7 to copy one off the VM).
"""
from __future__ import annotations

import os
import sqlite3
import sys
import tarfile
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

DATA = Path(os.environ.get("AROM_DATA", "/var/lib/arom/data"))
DEST = Path(os.environ.get("AROM_BACKUPS", "/var/backups/arom"))
KEEP_DAYS = int(os.environ.get("AROM_KEEP_DAYS", "7"))


def main() -> int:
    db = DATA / "coordinator.db"
    if not db.exists():
        print(f"no database at {db}; nothing to back up", file=sys.stderr)
        return 1
    DEST.mkdir(parents=True, exist_ok=True)
    os.chmod(DEST, 0o700)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    target = DEST / f"arom-{stamp}.tar.gz"
    with tempfile.TemporaryDirectory(dir=DEST) as tmp:
        snap = Path(tmp) / "coordinator.db"
        src = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=30)
        dst = sqlite3.connect(snap)
        try:
            src.backup(dst)
        finally:
            dst.close()
            src.close()
        check = sqlite3.connect(snap)
        try:
            ok = check.execute("PRAGMA integrity_check").fetchone()[0]
        finally:
            check.close()
        if ok != "ok":
            print(f"the copy failed SQLite's integrity check: {ok}", file=sys.stderr)
            return 1
        part = target.with_suffix(".part")
        with tarfile.open(part, "w:gz") as tar:
            tar.add(snap, arcname="coordinator.db")
            for extra in ("receipt_key.pem", "staging"):
                if (DATA / extra).exists():
                    tar.add(DATA / extra, arcname=extra)
        os.chmod(part, 0o600)
        part.replace(target)
    cutoff = time.time() - KEEP_DAYS * 86400
    removed = 0
    for old in DEST.glob("arom-*.tar.gz"):
        if old.stat().st_mtime < cutoff:
            old.unlink()
            removed += 1
    print(f"backup written: {target} ({target.stat().st_size} bytes); {removed} older than {KEEP_DAYS} days removed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
