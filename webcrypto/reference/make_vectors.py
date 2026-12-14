"""Regenerates webcrypto/test-vectors.json (deterministic nonces) for the browser cross-language check.

python -m webcrypto.reference.make_vectors
"""
from __future__ import annotations

import base64
import hashlib
import json
import pathlib

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature

from webcrypto.reference import bz_reference as bz

ROOT = pathlib.Path(__file__).resolve().parents[2]
PASSWORD = "correct horse battery staple"
SALT = bytes(range(16))


def counter_nonces():
    n = 0

    def fn(size: int) -> bytes:
        nonlocal n
        n += 1
        return n.to_bytes(size, "big")
    return fn


def b64url(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def main() -> None:
    k = bz.derive_user_keys(PASSWORD, base64.b64encode(SALT).decode())
    fid0 = "00112233445566778899aabbccddeeff"
    payloads = []
    for fid, name, data in [
        ("0f" * 16, "empty.txt", b""),
        ("1e" * 16, "hello.txt", b"hello \\0"),
        ("2d" * 16, "pattern.bin", bytes(i % 251 for i in range(3000))),
    ]:
        r = bz.encrypt(data, k["enc_key"], fid, name, nonce_fn=counter_nonces())
        payloads.append({"file_id": fid, "name": name, "plaintext_hex": data.hex(),
                         "container_hex": r["container"].hex(), "enc_name": r["enc_name"], "sha256": r["sha256"],
                         "compressed": r["compressed"]})

    # A known-good signed receipt (CONTRACT §14) for verifyReceipt().
    key = ec.derive_private_key(0xB2_0B2_0B2, ec.SECP256R1())
    receipt = {"v": 1, "file_id": fid0, "owner_id": "a" * 32, "size_cipher": 1234, "sha256": "b" * 64,
               "merkle_root": "c" * 64, "leaf_size": 1024, "leaf_count": 2, "holders": sorted(["d" * 32, "e" * 32]),
               "coverage_bp": 10000, "issued_sim": "2026-12-18T09:00:00+05:30"}
    canonical = json.dumps(receipt, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    r_, s_ = decode_dss_signature(key.sign(canonical.encode(), ec.ECDSA(hashes.SHA256())))
    nums = key.public_key().public_numbers()

    out = {
        "kdf": {"password": PASSWORD, "salt_b64": base64.b64encode(SALT).decode(),
                "master": bz.master_key(PASSWORD, SALT).hex(), "auth_key": k["auth_key"].hex(),
                "sha256_auth_key": hashlib.sha256(k["auth_key"]).hexdigest(), "enc_key": k["enc_key"].hex(),
                "file_id": fid0, "file_key": bz.file_key(k["enc_key"], fid0).hex()},
        "payloads": payloads,
        "receipt": {"canonical": canonical,
                    "sig_b64": base64.b64encode(r_.to_bytes(32, "big") + s_.to_bytes(32, "big")).decode(),
                    "jwk": {"kty": "EC", "crv": "P-256", "x": b64url(nums.x.to_bytes(32, "big")),
                            "y": b64url(nums.y.to_bytes(32, "big"))}},
    }
    path = ROOT / "webcrypto" / "test-vectors.json"
    path.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
