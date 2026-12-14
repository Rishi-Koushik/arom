"""Python reference for the browser crypto (CONTRACT §13). Byte-for-byte the same format as bzcrypto.js.

Keys:  master = PBKDF2-SHA256(NFKC(password), salt, 600000, 32)
       auth_key = HKDF(master, salt="", info="bz/auth/v1")   (sent b64 at register/login)
       enc_key  = HKDF(master, salt="", info="bz/enc/v1")    (never leaves the device)
       file_key = HKDF(enc_key, salt=file_id(16 bytes), info="bz/file/v1")
BZ1:   32-byte header, then per chunk: nonce(12) || AES-256-GCM(chunk, AAD = header || u32be(i))

CLI:
  python -m webcrypto.reference.bz_reference keys    --password P --salt B64
  python -m webcrypto.reference.bz_reference encrypt --password P --salt B64 --in FILE --out OUT.bz1 [--file-id HEX]
  python -m webcrypto.reference.bz_reference decrypt --password P --salt B64 --in OUT.bz1 --file-id HEX
                                                     --enc-name B64 --out FILE
"""
from __future__ import annotations

import argparse
import base64
import gzip
import hashlib
import os
import struct
import sys
import unicodedata
import uuid

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

ITERATIONS = 600_000
CHUNK_SIZE = 1 << 20
MAGIC = b"BZ1\x00"
NAME_AAD = b"bz/name/v1"
NO_COMPRESS = {"jpg", "jpeg", "png", "gif", "webp", "mp4", "mkv", "mp3", "zip", "rar", "7z", "gz"}


class BZ1Error(ValueError):
    pass


def _hkdf(ikm: bytes, info: bytes, salt: bytes = b"") -> bytes:
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=salt, info=info).derive(ikm)


def master_key(password: str, salt: bytes, iterations: int = ITERATIONS) -> bytes:
    pw = unicodedata.normalize("NFKC", password).encode("utf-8")
    return hashlib.pbkdf2_hmac("sha256", pw, salt, iterations, 32)


def derive_user_keys(password: str, salt_b64: str, iterations: int = ITERATIONS) -> dict:
    """{'auth_key': bytes, 'auth_key_b64': str, 'enc_key': bytes}"""
    master = master_key(password, base64.b64decode(salt_b64), iterations)
    auth = _hkdf(master, b"bz/auth/v1")
    return {"auth_key": auth, "auth_key_b64": base64.b64encode(auth).decode(), "enc_key": _hkdf(master, b"bz/enc/v1")}


def file_key(enc_key: bytes, file_id: str) -> bytes:
    fid = bytes.fromhex(file_id)
    if len(fid) != 16:
        raise ValueError("file_id must be 32 hex characters")
    return _hkdf(enc_key, b"bz/file/v1", salt=fid)


def read_key(enc_key: bytes, file_id: str) -> bytes:
    """Owner's read key for one file (CONTRACT-CHANGES #5): hosts keep only sha256(read_key) and hand the
    ciphertext to whoever shows the key, so the owner can download straight from a host if the coordinator is down."""
    return _hkdf(file_key(enc_key, file_id), b"bz/read/v1")


def read_hash(enc_key: bytes, file_id: str) -> str:
    return hashlib.sha256(read_key(enc_key, file_id)).hexdigest()


def new_file_id() -> str:
    return uuid.uuid4().hex


def new_user_salt() -> str:
    return base64.b64encode(os.urandom(16)).decode()


def should_compress(name: str) -> bool:
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    return ext not in NO_COMPRESS


def encrypt_name(name: str, fkey: bytes, nonce_fn=os.urandom) -> str:
    nonce = nonce_fn(12)
    return base64.b64encode(nonce + AESGCM(fkey).encrypt(nonce, name.encode("utf-8"), NAME_AAD)).decode()


def decrypt_name(enc_name_b64: str, fkey: bytes) -> str:
    raw = base64.b64decode(enc_name_b64)
    try:
        return AESGCM(fkey).decrypt(raw[:12], raw[12:], NAME_AAD).decode("utf-8")
    except InvalidTag:
        raise BZ1Error("BZ1: authentication failed (name)")


def header(flags: int, chunk_size: int, plain_len: int, chunk_count: int) -> bytes:
    return MAGIC + bytes([1, flags, 0, 0]) + struct.pack(">IQI", chunk_size, plain_len, chunk_count) + bytes(8)


def encrypt_with_file_key(data: bytes, fkey: bytes, name: str, compress: bool | None = None,
                          nonce_fn=os.urandom, chunk_size: int = CHUNK_SIZE) -> dict:
    if compress is None:
        compress = should_compress(name)
    plain = gzip.compress(data, compresslevel=6, mtime=0) if compress else data
    count = max(1, -(-len(plain) // chunk_size))
    hdr = header(1 if compress else 0, chunk_size, len(plain), count)
    aes = AESGCM(fkey)
    parts = [hdr]
    for i in range(count):
        nonce = nonce_fn(12)
        parts.append(nonce + aes.encrypt(nonce, plain[i * chunk_size:(i + 1) * chunk_size], hdr + struct.pack(">I", i)))
    container = b"".join(parts)
    return {"container": container, "sha256": hashlib.sha256(container).hexdigest(),
            "enc_name": encrypt_name(name, fkey, nonce_fn), "compressed": bool(compress), "size": len(container)}


def encrypt(data: bytes, enc_key: bytes, file_id: str, name: str, compress: bool | None = None,
            nonce_fn=os.urandom, chunk_size: int = CHUNK_SIZE) -> dict:
    return encrypt_with_file_key(data, file_key(enc_key, file_id), name, compress, nonce_fn, chunk_size)


def decrypt_with_file_key(container: bytes, fkey: bytes, enc_name: str | None = None) -> tuple[bytes, str | None]:
    if len(container) < 32:
        raise BZ1Error("BZ1: too short")
    hdr = container[:32]
    if hdr[:4] != MAGIC:
        raise BZ1Error("BZ1: bad magic")
    if hdr[4] != 1:
        raise BZ1Error(f"BZ1: unsupported version {hdr[4]}")
    flags = hdr[5]
    chunk_size, plain_len, count = struct.unpack(">IQI", hdr[8:24])
    if chunk_size == 0 or count != max(1, -(-plain_len // chunk_size)):
        raise BZ1Error("BZ1: inconsistent header")
    if len(container) != 32 + count * 28 + plain_len:
        raise BZ1Error("BZ1: length doesn't match the header (truncated or padded)")
    aes = AESGCM(fkey)
    out, pos = [], 32
    for i in range(count):
        n = chunk_size if i < count - 1 else plain_len - (count - 1) * chunk_size
        rec = container[pos:pos + 12 + n + 16]
        pos += 12 + n + 16
        try:
            out.append(aes.decrypt(rec[:12], rec[12:], hdr + struct.pack(">I", i)))
        except InvalidTag:
            raise BZ1Error("BZ1: authentication failed")
    plain = b"".join(out)
    data = gzip.decompress(plain) if flags & 1 else plain
    name = decrypt_name(enc_name, fkey) if enc_name else None
    return data, name


def decrypt(container: bytes, enc_key: bytes, file_id: str, enc_name: str | None = None) -> tuple[bytes, str | None]:
    return decrypt_with_file_key(container, file_key(enc_key, file_id), enc_name)


# ---------------------------------------------------------------- CLI

def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="python -m webcrypto.reference.bz_reference")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for cmd in ("keys", "encrypt", "decrypt"):
        p = sub.add_parser(cmd)
        p.add_argument("--password", required=True)
        p.add_argument("--salt", required=True, help="base64 salt (16 bytes)")
        if cmd != "keys":
            p.add_argument("--in", dest="inp", required=True)
            p.add_argument("--out", required=True)
            p.add_argument("--file-id", default=None)
        if cmd == "decrypt":
            p.add_argument("--enc-name", default=None)
    a = ap.parse_args(argv)
    keys = derive_user_keys(a.password, a.salt)
    if a.cmd == "keys":
        print(f"auth_key_b64 {keys['auth_key_b64']}")
        return
    if a.cmd == "encrypt":
        fid = a.file_id or new_file_id()
        with open(a.inp, "rb") as f:
            res = encrypt(f.read(), keys["enc_key"], fid, os.path.basename(a.inp))
        with open(a.out, "wb") as f:
            f.write(res["container"])
        print(f"file_id {fid}\nenc_name {res['enc_name']}\nsha256 {res['sha256']}\nsize {res['size']}")
        return
    if not a.file_id:
        sys.exit("--file-id is required to decrypt")
    with open(a.inp, "rb") as f:
        data, name = decrypt(f.read(), keys["enc_key"], a.file_id, a.enc_name)
    with open(a.out, "wb") as f:
        f.write(data)
    print(f"decrypted {len(data)} bytes" + (f" (name: {name})" if name else ""))


if __name__ == "__main__":
    main()
