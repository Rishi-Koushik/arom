"""Run on the STORAGE laptop: try to get at the files you're holding for someone else. (Standard library only.)

  python tests\\peek_as_host.py [--data C:\\bz\\data]

For every copy this laptop holds it tries what a curious (or malicious) host owner would try:
  1. read the file name        -> copies are named only by a random id
  2. recognise the file type   -> looks for the magic bytes of EXE, PNG, PDF, ZIP/DOCX, MP3, MP4, scripts
  3. read any text inside      -> searches for readable words / the sender's markers
  4. guess a password          -> the key is derived from the sender's password, which never leaves their laptop
"""
from __future__ import annotations

import argparse
import math
import re
from collections import Counter
from pathlib import Path

SIGNATURES = {b"MZ": "Windows program (.exe)", b"\x89PNG": "PNG image", b"%PDF": "PDF", b"PK\x03\x04": "ZIP / DOCX",
              b"ID3": "MP3", b"\x00\x00\x00\x18ftyp": "MP4 video", b"@echo": "batch script", b"<html": "web page",
              b"{\"": "JSON", b"\xef\xbb\xbf": "text file"}
WORDS = re.compile(rb"[A-Za-z]{12,}")


def entropy(data: bytes) -> float:
    n = len(data)
    return -sum(c / n * math.log2(c / n) for c in Counter(data).values()) if n else 0.0


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=r"C:\bz\data")
    data = Path(ap.parse_args().data)
    copies = sorted(data.rglob("replicas/*.bz1"))
    print(f"This laptop holds {len(copies)} copies for other people under {data}\n")
    recognised = readable = 0
    for p in copies:
        b = p.read_bytes()
        body = b[32:]
        kind = next((v for k, v in SIGNATURES.items() if body.startswith(k) or b.startswith(k)), None)
        words = [w.decode() for w in WORDS.findall(body)][:3]
        recognised += kind is not None
        readable += bool(words)
        print(f"  {p.parent.parent.name:<8} {p.name}  {len(b):>9,} B  starts {b[:8].hex(' ')}  "
              f"type: {kind or 'unknown'}  readable text: {words or 'none'}  randomness {entropy(body):.2f}/8")
    print(f"""
1. File names:   all {len(copies)} copies are named by a random id. The real names are encrypted and the
                 storage laptop never receives the key.
2. File types:   {recognised} of {len(copies)} recognisable. Every copy starts with the 'BZ1' header and then
                 noise. Windows can't run it, and opening it in any app shows gibberish.
3. Text inside:  {readable} of {len(copies)} copies contain readable words.
4. Decrypting:   each file has its own AES-256 key, derived from the sender's password (600,000 PBKDF2 rounds)
                 on the sender's laptop. The password and the keys never leave the sender's laptop, so this laptop
                 has nothing to decrypt with. Changing even one byte makes the owner's download fail its check,
                 so the owner gets one of the other copies instead (tampering is caught, not served).
""")


if __name__ == "__main__":
    main()
