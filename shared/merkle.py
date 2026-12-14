"""Merkle proofs (CONTRACT §12). Standard library only (the provider imports it on phones).

leaf hash  = SHA256(0x00 || chunk)
inner node = SHA256(0x01 || left || right)
odd node   = promoted unchanged (never duplicated); a promoted level adds no proof entry
"""
from __future__ import annotations

import hashlib

LEAF_SIZE = 1024


def _h(b: bytes) -> bytes:
    return hashlib.sha256(b).digest()


def leaf_hash(chunk: bytes) -> bytes:
    return _h(b"\x00" + chunk)


def leaf_hashes(data: bytes, leaf_size: int = LEAF_SIZE) -> list[bytes]:
    if not data:
        raise ValueError("data must be non-empty")
    return [leaf_hash(data[i:i + leaf_size]) for i in range(0, len(data), leaf_size)]


def _next_level(level: list[bytes]) -> list[bytes]:
    nxt = [_h(b"\x01" + level[i] + level[i + 1]) for i in range(0, len(level) - 1, 2)]
    if len(level) % 2:
        nxt.append(level[-1])
    return nxt


def root_from_leaf_hashes(leaves: list[bytes]) -> str:
    if not leaves:
        raise ValueError("no leaves")
    level = list(leaves)
    while len(level) > 1:
        level = _next_level(level)
    return level[0].hex()


def merkle_root(data: bytes, leaf_size: int = LEAF_SIZE) -> tuple[str, int]:
    leaves = leaf_hashes(data, leaf_size)
    return root_from_leaf_hashes(leaves), len(leaves)


def merkle_proof(leaves: list[bytes], index: int) -> list[list[str]]:
    if not 0 <= index < len(leaves):
        raise IndexError("leaf index out of range")
    proof, level, i = [], list(leaves), index
    while len(level) > 1:
        if i % 2 == 1:
            proof.append(["L", level[i - 1].hex()])
        elif i + 1 < len(level):
            proof.append(["R", level[i + 1].hex()])
        level, i = _next_level(level), i // 2
    return proof


def verify_proof(root_hex: str, index: int, leaf_bytes: bytes, proof: list[list[str]]) -> bool:
    """True if leaf_bytes at `index` hashes up to root_hex through `proof`.

    The index is checked against the proof's L/R path, so a valid proof for another leaf fails.
    """
    try:
        if index < 0:
            return False
        cur = leaf_hash(leaf_bytes)
        sides = []
        for side, hx in proof:
            sib = bytes.fromhex(hx)
            if len(sib) != 32 or side not in ("L", "R"):
                return False
            cur = _h(b"\x01" + sib + cur) if side == "L" else _h(b"\x01" + cur + sib)
            sides.append(side)
        return cur.hex() == root_hex and _path_fits_index(index, sides)
    except (ValueError, TypeError):
        return False


def _path_fits_index(index: int, sides: list[str]) -> bool:
    """The proof's L/R path must be possible for this index.

    At each tree level the node is a right child (bit 1 → an "L" entry) or a left child (bit 0 → an "R"
    entry, or no entry when the node was promoted). So the "L" entries must line up one-to-one with the
    index's 1-bits, and the "R" entries between them must fit into the 0-bits in between.
    """
    ones = [k for k in range(index.bit_length()) if index >> k & 1]
    if sides.count("L") != len(ones):
        return False
    prev, r_run, li = -1, 0, 0
    for side in sides:
        if side == "R":
            r_run += 1
            continue
        zeros_between = ones[li] - prev - 1
        if r_run > zeros_between:
            return False
        prev, r_run, li = ones[li], 0, li + 1
    return True
