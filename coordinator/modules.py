"""Finds the optional modules and falls back to coordinator/fallbacks.py when one is missing.

A folder that only holds a README is still importable as a namespace package, so a module only
counts as present when it really has the functions the contract names.
"""
from __future__ import annotations

import importlib
import logging
from dataclasses import dataclass, field
from typing import Any

from coordinator import fallbacks

log = logging.getLogger("coordinator.modules")

REQUIRED = {
    "placement": ("validate_schedule", "is_online", "near_boundary", "next_online", "coverage", "choose_holders"),
    "integrity": ("deliver_now", "verify_file", "fetch_replica", "request_exit", "make_receipt",
                  "receipt_public_jwk", "run_background"),
    "ledger": ("on_sim_hour", "on_provider_event", "summary", "quote"),
    "ai_availability": ("parse_schedule_text", "run_background", "predicted_slots", "insights"),
    "shared.merkle": ("merkle_root", "verify_proof", "merkle_proof", "leaf_hashes"),
}


def _try_import(name: str):
    try:
        mod = importlib.import_module(name)
    except ImportError as e:
        log.info("module %s not installed (%s)", name, e)
        return None
    except Exception:
        log.exception("module %s failed to import", name)
        return None
    missing = [f for f in REQUIRED[name] if not hasattr(mod, f)]
    if missing:
        log.info("module %s is not built yet (missing %s)", name, ", ".join(missing))
        return None
    return mod


@dataclass
class Modules:
    placement: Any = field(default_factory=lambda: fallbacks.placement)
    integrity: Any = field(default_factory=lambda: fallbacks.integrity)
    ledger: Any = field(default_factory=lambda: fallbacks.ledger)
    merkle: Any = field(default_factory=lambda: fallbacks.merkle)
    ai: Any = None  # None = not installed (routes answer 501)
    notes: list = field(default_factory=list)

    @classmethod
    def discover(cls) -> "Modules":
        m = cls()
        found = {
            "placement": _try_import("placement"),
            "integrity": _try_import("integrity"),
            "ledger": _try_import("ledger"),
            "ai_availability": _try_import("ai_availability"),
            "shared.merkle": _try_import("shared.merkle"),
        }
        if found["placement"]:
            m.placement = found["placement"]
        if found["integrity"]:
            m.integrity = found["integrity"]
        if found["ledger"]:
            m.ledger = found["ledger"]
        if found["shared.merkle"]:
            m.merkle = found["shared.merkle"]
        m.ai = found["ai_availability"]
        m.notes = [f"{k}: {'module' if v else 'fallback'}" for k, v in found.items()]
        return m

    def status(self) -> dict:
        return {
            "placement": not fallbacks.is_fallback(self.placement),
            "integrity": not fallbacks.is_fallback(self.integrity),
            "ledger": not fallbacks.is_fallback(self.ledger),
            "merkle": not fallbacks.is_fallback(self.merkle),
            "ai_availability": self.ai is not None,
        }
