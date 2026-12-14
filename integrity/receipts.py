"""Signed storage receipts (CONTRACT §14): ECDSA P-256 / SHA-256, raw r||s (64 bytes), base64."""
from __future__ import annotations

import base64
import json
import threading

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature, encode_dss_signature

from shared.clock import iso_sim

_lock = threading.Lock()
_keys: dict[str, ec.EllipticCurvePrivateKey] = {}


def _b64url(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def private_key(ctx) -> ec.EllipticCurvePrivateKey:
    path = ctx.data_dir / "receipt_key.pem"
    key_id = str(path)
    with _lock:
        if key_id in _keys and path.exists():
            return _keys[key_id]
        if path.exists():
            key = serialization.load_pem_private_key(path.read_bytes(), password=None)
        else:
            key = ec.generate_private_key(ec.SECP256R1())
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                               serialization.NoEncryption()))
        _keys[key_id] = key
        return key


def sign(ctx, canonical: str) -> str:
    der = private_key(ctx).sign(canonical.encode("utf-8"), ec.ECDSA(hashes.SHA256()))
    r, s = decode_dss_signature(der)
    return base64.b64encode(r.to_bytes(32, "big") + s.to_bytes(32, "big")).decode()


def verify(public_key: ec.EllipticCurvePublicKey, canonical: str, sig_b64: str) -> bool:
    raw = base64.b64decode(sig_b64)
    if len(raw) != 64:
        return False
    der = encode_dss_signature(int.from_bytes(raw[:32], "big"), int.from_bytes(raw[32:], "big"))
    try:
        public_key.verify(der, canonical.encode("utf-8"), ec.ECDSA(hashes.SHA256()))
        return True
    except Exception:
        return False


def receipt_public_jwk(ctx) -> dict:
    nums = private_key(ctx).public_key().public_numbers()
    return {"kty": "EC", "crv": "P-256", "x": _b64url(nums.x.to_bytes(32, "big")),
            "y": _b64url(nums.y.to_bytes(32, "big"))}


def make_receipt(ctx, file_id: str, coverage_c1: float, holders: list[str]) -> tuple[dict, str]:
    conn = ctx.db()
    try:
        f = conn.execute("SELECT * FROM files WHERE id=?", (file_id,)).fetchone()
        if f is None:
            raise KeyError(file_id)
        receipt = {"v": 1, "file_id": f["id"], "owner_id": f["owner_id"], "size_cipher": int(f["size_cipher"]),
                   "sha256": f["sha256"], "merkle_root": f["merkle_root"],
                   "leaf_size": int(ctx.config["leaf_size"]), "leaf_count": int(f["leaf_count"]),
                   "holders": sorted(holders), "coverage_bp": int(round(coverage_c1 * 10000)),
                   "issued_sim": iso_sim(ctx.clock.now())}
        canonical = json.dumps(receipt, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        sig = sign(ctx, canonical)
        conn.execute("UPDATE files SET receipt_json=?, receipt_sig=? WHERE id=?", (canonical, sig, file_id))
        conn.commit()
    finally:
        conn.close()
    return receipt, sig
