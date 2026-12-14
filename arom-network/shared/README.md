# shared/: small files used by several modules

| File | Owner | Used by |
|---|---|---|
| `__init__.py` | 01 | everyone (makes `shared` a package) |
| `config.py` | 01 | 01, 03, 07, 11 (`load_config()`, CONTRACT §3) |
| `clock.py` | 01 | 01, and anyone needing sim time inside the coordinator (CONTRACT §5) |
| `presets.json` | 02 | 01 (serves `/api/presets`), 04, 06, 08 (CONTRACT §6) |
| `merkle.py` | 03 | 01, 03, 04 (CONTRACT §12; **delivered first**) |
| `privacy.py` | 01 | 01, 07 (`mask_name()`: how an account name may appear where no login is needed, CONTRACT-CHANGES #8) |

**Rules:**
- Only the owner edits a file here.
- Everything in `shared/` is **standard library only**, because the provider agent imports it on phones too.
