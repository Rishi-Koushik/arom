"""python -m unittest discover -s webcrypto -p "test_*.py"   (from ROOT)"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from coordinator.container import check_file, expected_length  # noqa: E402
from webcrypto.reference import bz_reference as bz  # noqa: E402

SALT_B64 = base64.b64encode(bytes(range(16))).decode()
VECTORS = json.loads((ROOT / "webcrypto" / "test-vectors.json").read_text(encoding="utf-8"))


class TestKdf(unittest.TestCase):
    def test_contract_vector(self):
        k = bz.derive_user_keys("correct horse battery staple", SALT_B64)
        self.assertEqual(bz.master_key("correct horse battery staple", bytes(range(16))).hex(),
                         "ef177144eec9420cbc1093d2a8b344a92bc506d0d4ec9c028dd19f8324d8c1e6")
        self.assertEqual(k["auth_key"].hex(), "41e5328a73837c331567e82031183e425d8300a5a5b98a07b69225a7aa44e365")
        self.assertEqual(hashlib.sha256(k["auth_key"]).hexdigest(),
                         "ca38260335e43f6a47a5fb974381fe6620f140185f18b6654efc426a3744392e")
        self.assertEqual(k["enc_key"].hex(), "5e1de923feefbb14019a933d4056bdc3d8134d8f393d678d394eeb8b537ad06b")
        self.assertEqual(bz.file_key(k["enc_key"], "00112233445566778899aabbccddeeff").hex(),
                         "33f430f451c17d135138df14f58ed6e77cfa0ab7c6e471ab1d803b95848c8d66")


class TestContainer(unittest.TestCase):
    key = os.urandom(32)

    def roundtrip(self, data: bytes, name: str, compress=None):
        fid = bz.new_file_id()
        res = bz.encrypt(data, self.key, fid, name, compress=compress)
        self.assertEqual(expected_length(res["container"][:32]), len(res["container"]))
        out, got_name = bz.decrypt(res["container"], self.key, fid, res["enc_name"])
        self.assertEqual(out, data)
        self.assertEqual(got_name, name)
        return fid, res

    def test_sizes(self):
        for n in (0, 1, 1048575, 1048576, 1048577, 5 * 1024 * 1024):
            data = os.urandom(n)
            self.roundtrip(data, "x.bin", compress=False)
            self.roundtrip(data, "x.txt", compress=True)

    def test_compression_choice(self):
        _, res = self.roundtrip(b"a" * 100000, "notes.txt")
        self.assertTrue(res["compressed"])
        self.assertLess(res["size"], 1000)
        _, res = self.roundtrip(b"a" * 1000, "photo.JPG")
        self.assertFalse(res["compressed"])

    def test_flipped_byte_fails(self):
        fid, res = self.roundtrip(os.urandom(3000), "a.bin")
        c = bytearray(res["container"])
        c[100] ^= 1
        with self.assertRaises(bz.BZ1Error):
            bz.decrypt(bytes(c), self.key, fid)

    def test_truncation_fails(self):
        data = os.urandom(2 * 1048576 + 10)
        fid, res = self.roundtrip(data, "a.bin", compress=False)
        last = 12 + 10 + 16
        with self.assertRaises(bz.BZ1Error):
            bz.decrypt(res["container"][:-last], self.key, fid)

    def test_changed_header_fails(self):
        fid, res = self.roundtrip(os.urandom(3000), "a.bin", compress=False)
        c = bytearray(res["container"])
        c[5] ^= 1  # flags byte: still parses, but the AAD no longer matches
        with self.assertRaises(bz.BZ1Error):
            bz.decrypt(bytes(c), self.key, fid)

    def test_wrong_key_fails(self):
        fid, res = self.roundtrip(b"secret", "a.txt")
        with self.assertRaises(bz.BZ1Error):
            bz.decrypt(res["container"], os.urandom(32), fid, res["enc_name"])

    def test_coordinator_accepts_container(self):
        import tempfile
        _, res = self.roundtrip(os.urandom(5000), "a.bin")
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d) / "c.bz1"
            p.write_bytes(res["container"])
            check_file(p)  # raises if the coordinator would reject it


class TestVectorsFile(unittest.TestCase):
    """test-vectors.json must still decrypt with the reference (the browser checks the same file)."""

    def test_vectors(self):
        enc_key = bytes.fromhex(VECTORS["kdf"]["enc_key"])
        for v in VECTORS["payloads"]:
            data, name = bz.decrypt(bytes.fromhex(v["container_hex"]), enc_key, v["file_id"], v["enc_name"])
            self.assertEqual(data.hex(), v["plaintext_hex"])
            self.assertEqual(name, v["name"])
            self.assertEqual(hashlib.sha256(bytes.fromhex(v["container_hex"])).hexdigest(), v["sha256"])


if __name__ == "__main__":
    unittest.main()
