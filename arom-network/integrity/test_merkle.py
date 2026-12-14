"""CONTRACT §12 vectors for shared/merkle.py.  python -m unittest discover -s integrity -p "test_*.py" """
from __future__ import annotations

import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from shared import merkle as m  # noqa: E402

D1 = b"backslash zero"
D3 = bytes(i % 251 for i in range(2600))
D5 = bytes(i % 7 for i in range(4097))


class TestMerkle(unittest.TestCase):
    def test_roots(self):
        self.assertEqual(m.merkle_root(D1), ("a3b8e31de1d1a2994ad32fd1e09d5a106806cc01c1f948ff43d3edba755d3fde", 1))
        self.assertEqual(m.merkle_root(D3), ("d0acec7643d037994dc83798d44f8b65a6ae114d0282195a188ed9b3801b935a", 3))
        self.assertEqual(m.merkle_root(D5), ("df8468ffe9cf36c2821e3fbe62af3ab6c3a42b15ab04b7209a2c650238c9ddc6", 5))

    def test_proofs(self):
        l3, l5 = m.leaf_hashes(D3), m.leaf_hashes(D5)
        self.assertEqual(m.merkle_proof(l3, 0), [
            ["R", "c6e702d49ba0529906bb6348c03dc1238404529f90d001ffe7c3addbf54ccd81"],
            ["R", "97f90089589e41cc44f2fc4745185b08ea004e2248cb0a35bc9aa97aaa1c499d"]])
        self.assertEqual(m.merkle_proof(l3, 2), [["L", "99007acf42ce9d9396e48147c28256b05bfa2c8f8a4f331415ecec7eb42e36ff"]])
        self.assertEqual(m.merkle_proof(l5, 4), [["L", "79934e6b63406a89afc1046f2a7c7ca26fa7db30245ad73072ddc98066a952bd"]])

    def test_every_leaf_verifies(self):
        for data in (D1, D3, D5, bytes(range(256)) * 41):
            root, n = m.merkle_root(data)
            leaves = m.leaf_hashes(data)
            for i in range(n):
                self.assertTrue(m.verify_proof(root, i, data[i * 1024:(i + 1) * 1024], m.merkle_proof(leaves, i)), i)

    def test_rejections(self):
        root, _ = m.merkle_root(D5)
        leaves = m.leaf_hashes(D5)
        leaf1 = D5[1024:2048]
        proof1 = m.merkle_proof(leaves, 1)
        flipped = bytes([leaf1[0] ^ 1]) + leaf1[1:]
        self.assertFalse(m.verify_proof(root, 1, flipped, proof1))           # flipped byte
        self.assertFalse(m.verify_proof(root, 0, leaf1, proof1))             # wrong index
        self.assertFalse(m.verify_proof(root, 3, leaf1, proof1))             # wrong index
        self.assertFalse(m.verify_proof(root, 1, leaf1, proof1[:-1]))        # truncated proof
        self.assertFalse(m.verify_proof(root, 1, leaf1, [["X", "00" * 32]]))  # junk
        self.assertTrue(m.verify_proof(root, 1, leaf1, proof1))

    def test_empty_data_rejected(self):
        with self.assertRaises(ValueError):
            m.merkle_root(b"")


if __name__ == "__main__":
    unittest.main()
