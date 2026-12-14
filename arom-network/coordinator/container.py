"""BZ1 structure check (CONTRACT §13). The coordinator can't decrypt; it only checks the shape."""
from __future__ import annotations

import pathlib
import struct

MAGIC = b"BZ1\x00"
HEADER_LEN = 32
NONCE_LEN = 12
TAG_LEN = 16


class ContainerError(ValueError):
    pass


def expected_length(header: bytes) -> int:
    """Total container length the header promises. Raises ContainerError if the header is malformed."""
    if len(header) < HEADER_LEN:
        raise ContainerError("file is shorter than the 32-byte header")
    if header[0:4] != MAGIC:
        raise ContainerError("not a BZ1 container (bad magic)")
    if header[4] != 1:
        raise ContainerError(f"unsupported BZ1 version {header[4]}")
    chunk_size, plain_len, chunk_count = struct.unpack(">IQI", header[8:24])
    if chunk_size == 0:
        raise ContainerError("chunk_size is 0")
    want_count = max(1, -(-plain_len // chunk_size))
    if chunk_count != want_count:
        raise ContainerError(f"chunk_count {chunk_count} doesn't match plain_len (expected {want_count})")
    return HEADER_LEN + chunk_count * (NONCE_LEN + TAG_LEN) + plain_len


def check_file(path: pathlib.Path) -> None:
    size = path.stat().st_size
    with open(path, "rb") as f:
        header = f.read(HEADER_LEN)
    want = expected_length(header)
    if size != want:
        raise ContainerError(f"length is {size} bytes but the header says {want}")
