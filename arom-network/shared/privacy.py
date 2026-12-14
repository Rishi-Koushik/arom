"""Privacy helpers shared by the coordinator and the ledger (CONTRACT-CHANGES #8). Standard library only."""
from __future__ import annotations


def mask_name(name) -> str:
    """An account name as anyone on the LAN may see it: a***@example.com, or a*** for a plain name.

    In AROM the account name is the user's email, so the full name is shown only to the account itself."""
    n = str(name or "").strip()
    if "@" in n:
        local, _, domain = n.rpartition("@")
        return f"{local[:1] or '?'}***@{domain}"
    return f"{n[:1] or '?'}***"
