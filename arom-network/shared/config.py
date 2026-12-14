"""Config loader (CONTRACT §3). Standard library only.

load_config() merges, in order: built-in defaults -> ROOT/config.json -> the file in env BZ_CONFIG.
Nested dicts merge recursively; lists and scalars replace.
"""
from __future__ import annotations

import copy
import json
import os
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent

DEFAULTS: dict = {
    "coordinator": {"host": "0.0.0.0", "port": 8000},
    "data_dir": "data",
    "demo_mode": True,
    "clock": {"speed": 360, "start_time": "08:00"},
    "replicas": 3,
    # CONTRACT-CHANGES #14: new copies go only to hosts that are on right now (the standby only when no main host
    # is), a copy parked on a standby host moves to a main host once one is on, and a host's "lost" copies are
    # checked again when it comes back. Off by default (the LAN demo plans copies around hosts' shifts).
    "dynamic_placement": False,
    "leaf_size": 1024,
    "max_file_mb": 100,
    "audit": {"interval_s": 5, "batch": 3, "leaves_per_audit": 4, "deadline_s": 2.0},
    "liveness": {"heartbeat_interval_s": 3, "grace_s": 12, "boundary_grace_sim_min": 15, "lost_after_sim_h": 12},
    "repair": {"interval_s": 3},
    "vetting": {"audits_to_pass": 10, "max_vetting_holders_per_file": 1},
    "reputation": {"start": 0.5, "alpha": 0.1, "suspend_below": 0.2, "suspend_after_bad_proofs": 2},
    "coverage": {"warn_below": 0.95},
    "pricing": {
        "tiers": [
            {"up_to_gb": 100, "paise_per_gb_month": 30},
            {"up_to_gb": 1000, "paise_per_gb_month": 25},
            {"up_to_gb": 10000, "paise_per_gb_month": 20},
            {"up_to_gb": None, "paise_per_gb_month": 18},
        ],
        "payout_paise_per_gb_month": 5,
        "platform_overhead_paise_per_gb_month": 2,
        "hold_pct_while_vetting": 50,
        "demo_billing_scale": 1000,
    },
    "compare": {
        "google_one_monthly_paise": [{"gb": 100, "paise": 13000}, {"gb": 2000, "paise": 65000}],
        "b2_usd_per_tb_month": 6.95,
        "inr_per_usd": 87,
    },
    "ai": {"enabled": True, "llm_url": "", "llm_model": "", "llm_api_key_env": "BZ_LLM_API_KEY",
           "min_observations_per_slot": 3},
    # Email verification (CONTRACT-CHANGES #7). Off until the network's owner sets up a mail server.
    # The SMTP username and password come only from env BZ_SMTP_USER / BZ_SMTP_PASSWORD, never from a file.
    "email": {"enabled": False, "smtp_host": "", "smtp_port": 587, "security": "starttls", "ca_file": "",
              "from": "", "timeout_s": 15, "code_ttl_min": 30, "max_tries_per_code": 5, "resend_cooldown_s": 60,
              "sends_per_account_per_hour": 5, "sends_per_source_per_hour": 20,
              "verify_tries_per_account_per_hour": 20, "verify_tries_per_source_per_hour": 60},
    # Login and sign-up limits (CONTRACT-CHANGES #10). 0 turns one off. Kept in memory only.
    "auth_limits": {"login_fails_per_name": 10, "login_fails_per_source": 10, "login_window_min": 15,
                    "signups_per_source_per_hour": 10},
}


def _merge(base: dict, over: dict) -> dict:
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            _merge(base[k], v)
        else:
            base[k] = copy.deepcopy(v)
    return base


def _read(path: pathlib.Path) -> dict:
    # utf-8-sig tolerates a BOM written by PowerShell 5.
    with open(path, encoding="utf-8-sig") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError(f"{path}: config must be a JSON object")
    return data


def load_config() -> dict:
    cfg = copy.deepcopy(DEFAULTS)
    root_cfg = ROOT / "config.json"
    if root_cfg.exists():
        _merge(cfg, _read(root_cfg))
    extra = os.environ.get("BZ_CONFIG")
    if extra:
        _merge(cfg, _read(pathlib.Path(extra)))
    if not cfg.get("demo_mode"):
        cfg["clock"]["speed"] = 1
    return cfg


def data_dir(cfg: dict) -> pathlib.Path:
    """Absolute data folder: relative paths are taken from ROOT."""
    p = pathlib.Path(cfg.get("data_dir", "data"))
    return p if p.is_absolute() else ROOT / p
