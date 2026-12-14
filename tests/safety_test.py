"""Safety test: every kind of file goes A → hosts → A intact, and it's safe both ways.

  python tests\\safety_test.py          (from ROOT; ~1–2 minutes; uses ports 8100 and 9101–9106)

Sender (A) → host (B):
  * B only ever holds ciphertext: files named <32 hex>.bz1/.leaves, starting with the BZ1 magic, high entropy,
    no plaintext, no original file names anywhere in B's folder (not even its logs).
  * A real Windows program (.exe) and scripts (.bat/.ps1/.py) that would write a canary file if they ever ran:
    the canary must never appear, and B's host process must never start a child process.
  * B refuses a raw, unencrypted program pushed straight at it (only BZ1 containers are stored).
B → A (a malicious or broken host):
  * A tampered copy (even one replaced by an .exe) fails AES-GCM authentication: A never gets the bad bytes.
  * A host that hands back a different file's container is caught too (per-file key + header AAD).
  * The download path serves a good copy or nothing; A only writes the decrypted file, never runs it.
"""
from __future__ import annotations

import gzip
import hashlib
import io
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile
import zlib
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from helpers import Client, System, bz, unique, wait_until  # noqa: E402

CANARY_DIR = Path(tempfile.mkdtemp(prefix="bz-canary-"))
CANARY = CANARY_DIR / "CANARY_RAN.txt"
RESULTS: list[tuple[bool, str, str]] = []


def check(ok: bool, what: str, detail: str = "") -> bool:
    RESULTS.append((bool(ok), what, detail))
    print(f"{'PASS' if ok else 'FAIL'}  {what}" + (f"  ({detail})" if detail else ""), flush=True)
    return bool(ok)


def entropy(data: bytes) -> float:
    n = len(data)
    return -sum(c / n * math.log2(c / n) for c in Counter(data).values()) if n else 0.0


# ---------------------------------------------------------------- sample files of every kind

def png(marker: bytes) -> bytes:
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    raw = b"".join(b"\x00" + bytes((x * 7 + y * 3) % 256 for x in range(64 * 3)) for y in range(64))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 64, 64, 8, 2, 0, 0, 0))
            + chunk(b"tEXt", b"Comment\x00" + marker) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def zip_of(members: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as z:
        for n, d in members.items():
            z.writestr(n, d)
    return buf.getvalue()


def samples() -> dict[str, bytes]:
    c = str(CANARY).replace("\\", "\\\\")
    m = lambda tag: f"BZMARK-{tag}-7f3a".encode()  # noqa: E731
    exe = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "whoami.exe"
    files = {
        "notes.txt": "Plain notes ✓ ünïcödé 日本語 ".encode() * 40 + m("txt"),
        "empty.txt": b"",
        "config.json": json.dumps({"secret": m("json").decode(), "n": list(range(50))}).encode(),
        "table.csv": b"name,amount\n" + b"".join(f"row{i},{i * 3}\n".encode() for i in range(300)) + m("csv"),
        "page.html": b"<html><script>alert('x')</script><p>" + m("html") + b"</p></html>",
        "photo.png": png(m("png")),
        "scan.pdf": b"%PDF-1.4\n1 0 obj<<>>stream\n" + m("pdf") + b"\nendstream endobj\n%%EOF\n",
        "résumé final (v2).docx": zip_of({"word/document.xml": b"<w:t>" + m("docx") + b"</w:t>"}),
        "archive.zip": zip_of({"inner/readme.txt": m("zip"), "inner/run.bat": b"del /q *.*"}),
        "song.mp3": b"ID3\x04\x00\x00\x00\x00\x00\x00" + os.urandom(2 * 1024 * 1024),
        "movie-clip.mp4": b"\x00\x00\x00\x18ftypmp42" + os.urandom(6 * 1024 * 1024 + 123),  # several 1 MiB chunks
        "whoami.exe": exe.read_bytes(),  # a real, harmless Windows program
        "run_me.bat": f'@echo off\r\necho batch ran > "{CANARY}"\r\nREM {m("bat").decode()}\r\n'.encode(),
        "run_me.ps1": f'Set-Content -Path "{CANARY}" -Value "ps1 ran"  # {m("ps1").decode()}\r\n'.encode(),
        "run_me.py": f'open(r"{c}", "w").write("py ran")  # {m("py").decode()}\n'.encode(),
        "install.msi.txt.exe": b"MZ" + b"\x90" * 62 + b"This program cannot be run in DOS mode." + os.urandom(4000),
    }
    return files


def needles(name: str, data: bytes) -> list[bytes]:
    """Byte strings that must never show up on a host: markers, the file name, and plaintext slices."""
    out = [name.encode("utf-8"), Path(name).stem.encode("utf-8")]
    out += re.findall(rb"BZMARK-[a-z0-9]+-7f3a", data)
    if b"This program cannot be run in DOS mode" in data:
        out.append(b"This program cannot be run in DOS mode")
    for frac in (0.25, 0.5, 0.75):  # plaintext slices (also catches random/binary content)
        if len(data) >= 256:
            i = int(len(data) * frac)
            out.append(data[i:i + 48])
    return [n for n in out if len(n) >= 6]


def children_of(pid: int) -> list[str]:
    ps = (f"Get-CimInstance Win32_Process -Filter 'ParentProcessId={pid}' | "
          "ForEach-Object { $_.Name + ' ' + $_.ProcessId }")
    r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, timeout=60)
    return [ln for ln in r.stdout.splitlines() if ln.strip() and not ln.lower().startswith("conhost")]


# ---------------------------------------------------------------- the run

def main() -> int:
    files = samples()
    s = System(n_providers=6, speed=3600, port=8100, base_port=9100).start()
    try:
        c = Client(s.base)
        c.signup(unique("sender"), "sender password for the safety test")
        s.goto(10)
        infos = {}
        t = time.perf_counter()
        for name, data in files.items():
            infos[name] = c.upload(data, name)
        total = sum(map(len, files.values()))
        check(True, f"uploaded {len(files)} files of every kind ({total / 1e6:.1f} MB)",
              f"{time.perf_counter() - t:.1f} s, encrypted on the sender")
        fids = {n: i["file_id"] for n, i in infos.items()}
        s.cycle_until(lambda: all(c.file(f)["good_copies"] == 3 for f in fids.values()), rounds=6,
                      what="3 stored copies of every file")
        wait_until(lambda: not any(s.staged(f) for f in fids.values()), 15, what="staging cleanup")
        check(True, "every file reached 3 hosts; the coordinator's staging copy was deleted")

        # ---- A → B: what is on the hosts' disks
        hosts = sorted((s.tmp / "providers").iterdir())
        all_needles = {n: needles(n, d) for n, d in files.items()}
        bad_names, leaks, not_bz1, low_entropy, blobs = [], [], [], [], 0
        for h in hosts:
            for p in h.rglob("*"):
                if not p.is_file():
                    continue
                rel = p.relative_to(s.tmp)
                content = p.read_bytes()
                if p.parent.name == "replicas":
                    if not re.fullmatch(r"[0-9a-f]{32}\.(bz1|leaves|read)", p.name):
                        bad_names.append(str(rel))
                    if p.suffix == ".bz1":
                        blobs += 1
                        if content[:4] != b"BZ1\x00" or content[:2] == b"MZ":
                            not_bz1.append(str(rel))
                        if len(content) > 8192 and entropy(content[32:]) < 7.9:
                            low_entropy.append(f"{rel} {entropy(content[32:]):.2f}")
                for fname, ns in all_needles.items():
                    for n in ns:
                        if n in content or n.decode("utf-8", "ignore") in str(rel):
                            leaks.append(f"{fname} → {rel}")
                            break
        check(blobs == 3 * len(files), f"hosts hold exactly {3 * len(files)} encrypted copies", f"{blobs} found")
        check(not bad_names, "host files are only <id>.bz1 / <id>.leaves: no .exe/.bat/.ps1/.py anywhere",
              ", ".join(bad_names[:5]))
        check(not not_bz1, "every stored copy starts with the BZ1 header (Windows can't run it)", ", ".join(not_bz1[:5]))
        check(not low_entropy, "stored copies look like random noise (entropy ≥ 7.9 bits/byte)",
              ", ".join(low_entropy[:5]))
        check(not leaks, "no plaintext, marker or file name on any host (copies, logs, settings)",
              "; ".join(leaks[:5]))

        coord_leaks = []
        for p in s.data.rglob("*"):
            if p.is_file():
                content = p.read_bytes()
                for fname, ns in all_needles.items():
                    if any(n in content for n in ns):
                        coord_leaks.append(f"{fname} → {p.relative_to(s.tmp)}")
        check(not coord_leaks, "the coordinator's database and folders hold no plaintext or file names",
              "; ".join(coord_leaks[:5]))

        # ---- nothing ever ran on B
        check(not CANARY.exists(), "the .bat/.ps1/.py canaries never ran (no canary file)")
        kids = {name: children_of(p.pid) for name, p in s.hosts.items()}
        check(not any(kids.values()), "no host process started any child process (no programs, no background apps)",
              json.dumps({k: v for k, v in kids.items() if v}))
        tok = s.token(s.profiles[0]["name"])
        raw_exe = files["whoami.exe"]
        r = urllib.request.Request(f"http://127.0.0.1:{s.profiles[0]['port']}/replicas/{'e' * 32}", data=raw_exe,
                                   method="PUT", headers={
                                       "X-Provider-Token": tok, "X-SHA256": hashlib.sha256(raw_exe).hexdigest(),
                                       "X-Merkle-Root": "0" * 64, "Content-Type": "application/octet-stream"})
        s.goto(7, settle=2)  # morning host on
        try:
            urllib.request.urlopen(r, timeout=10)
            code = 201
        except urllib.error.HTTPError as e:
            code = e.code
        stored = (hosts[0] / "replicas" / f"{'e' * 32}.bz1").exists()
        check(code == 400 and not stored, "a host refuses a raw unencrypted .exe pushed straight at it",
              f"HTTP {code}")

        # ---- B → A: everything comes back exactly, decrypted only on the sender
        out = Path(tempfile.mkdtemp(prefix="bz-download-"))
        bad = []
        for name, data in files.items():
            got, got_name, served = c.download(fids[name], infos[name]["enc_name"])
            if got != data or got_name != name:
                bad.append(name)
            (out / got_name).write_bytes(got)
        check(not bad, f"all {len(files)} files downloaded, decrypted and byte-identical with their names",
              ", ".join(bad))
        r = subprocess.run([str(out / "whoami.exe")], capture_output=True, text=True, timeout=30)
        check(r.returncode == 0 and r.stdout.strip(), "the downloaded program still works on the sender (A) when "
              "the user runs it", r.stdout.strip())

        # ---- B → A: a malicious host
        victim = "photo.png"
        fid = fids[victim]
        holder_dirs = [h for h in hosts if (h / "replicas" / f"{fid}.bz1").exists()]
        evil = holder_dirs[0] / "replicas" / f"{fid}.bz1"
        good = evil.read_bytes()
        mal = (b"MZ" + b"\x90" * 62 + b"This program cannot be run in DOS mode." + os.urandom(len(good)))[:len(good)]
        flipped = bytearray(good)
        flipped[len(good) // 2] ^= 0x01
        other = next(p for p in (holder_dirs[0] / "replicas").glob("*.bz1") if p.stem != fid).read_bytes()
        results = {}
        for label, blob in (("one flipped bit", bytes(flipped)), ("replaced by an .exe", mal),
                            ("truncated", good[:-10]), ("another file's container", other)):
            try:
                bz.decrypt(blob, c.enc_key, fid, infos[victim]["enc_name"])
                results[label] = "ACCEPTED"
            except Exception as e:  # noqa: BLE001
                results[label] = type(e).__name__
        check(all(v != "ACCEPTED" for v in results.values()),
              "a bad copy from a host is rejected on the sender: tampered, swapped for an .exe, truncated, or "
              "another file", json.dumps(results))

        evil.write_bytes(mal)  # the host now really serves a malicious copy
        served_ok, served_bad = 0, 0
        for hour in (7, 15, 23):
            s.goto(hour, settle=1)
            try:
                got, _, by = c.download(fid, infos[victim]["enc_name"])
                if got == files[victim]:
                    served_ok += 1
                else:
                    served_bad += 1
            except Exception:  # noqa: BLE001
                pass
        check(served_bad == 0 and served_ok >= 1, "with one host serving a malicious copy, downloads still return "
              "the real file (or nothing), never the bad bytes", f"{served_ok} good, {served_bad} bad")
        check(not CANARY.exists() and not any(children_of(p.pid) for p in s.hosts.values()),
              "still nothing executed on any host at the end")
        shutil.rmtree(out, ignore_errors=True)
    finally:
        s.stop()
        shutil.rmtree(CANARY_DIR, ignore_errors=True)
    passed = sum(ok for ok, _, _ in RESULTS)
    print(f"\n{passed}/{len(RESULTS)} checks passed")
    return 0 if passed == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
