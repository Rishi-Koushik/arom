# Backslash Zero (\0): shared contract v1.0

**Every module follows this file.** It is the only thing that lets 12 separately-built parts fit together.
If something here is wrong or missing:
- **Don't silently change it.** Append a proposal to `CONTRACT-CHANGES.md` (create the file if needed). Include your module number, what's wrong, and what you propose. Module 10 (integration) decides.
- **Purely additive changes are fine** (an extra optional JSON field, an extra endpoint nobody else depends on), but log them in `CONTRACT-CHANGES.md` too.

---

## 0. What we are building

People on the **same Wi-Fi / LAN** store files on each other's spare disk space.

1. A file is **compressed and encrypted in the uploader's browser**.
2. **3 encrypted copies** are placed on **3 different provider devices**. The devices are chosen so that their declared **usage times** (asked when the provider account is created) **together cover all 24 hours**, so the file is reachable at any time.
3. The coordinator checks the copies are really there (**Merkle proofs**), but only during hours when that device should be on.
4. If a copy is corrupted, or a device vanishes, the coordinator **re-creates the copy** on another device whose hours fill the gap.
5. Hosts earn credits; users are billed per GB.

This is a LAN-only prototype for **Hack With Hyderabad 4.0**.

**Roles:**
- **A**: user (browser).
- **B**: provider / host (a device running the provider agent).
- **C**: coordinator (one server process).

---

## 1. Repository layout and ownership

The repository root is `D:\Claude\project1\` and is called `ROOT` below. Run everything **from ROOT** with `python -m <package>`.

| Path | Owner | What |
|---|---|---|
| `README.md`, `CONTRACT.md`, `SCOPE.md`, `comparison.html` | planning (done) | Read-only for modules |
| `CONTRACT-CHANGES.md` | everyone (append only) | Proposed contract changes |
| `requirements.txt`, `config.json` | **01** | Python deps and default config (§3) |
| `coordinator/` | **01** | FastAPI app, DB schema, routes, event bus, clock loop |
| `shared/config.py`, `shared/clock.py` | **01** | Config loader and simulated clock |
| `placement/` + `shared/presets.json` | **02** | Schedules, coverage, holder selection |
| `integrity/` + `shared/merkle.py` | **03** | Merkle proofs, audits, liveness, delivery, repair, receipts |
| `provider/` | **04** | Provider (host) agent. **Python standard library only** |
| `webcrypto/` | **05** | Browser crypto library (+ Python reference implementation) |
| `webapp/` | **06** | User web app (served at `/`) |
| `ledger/` | **07** | Billing and host earnings |
| `dashboard/` | **08** | Live network dashboard (served at `/dashboard/`) |
| `launcher/` + `run.py` | **09** | Start everything (local or LAN), demo reset |
| `tests/` | **10** | End-to-end tests, chaos scripts, demo runbook |
| `ai_availability/` | **11** | Plain-language schedule parsing + learned availability |
| `pitch/` | **12** | Pitch script, slides outline, judge Q&A |
| `data/` | runtime | Database, staging, provider storage, logs (never commit) |

**Rules:**
- Only edit files you own.
- Every Python package folder needs an `__init__.py`; `shared/` is a package too. Its `__init__.py` is created by 01; if it's missing when you need it, create an empty one.
- Python 3.12. No Node.js build steps: browser code is plain ES modules.
- Dependencies come only from `requirements.txt`: `fastapi`, `uvicorn`, `httpx`, `cryptography`. Only 01 edits that file; ask 01/10 to add anything else.

---

## 2. Processes, ports, URLs

| Process | Command (from ROOT) | Default address |
|---|---|---|
| Coordinator | `python -m coordinator [--port 8000]` | `http://<C-ip>:8000` |
| Provider | `python -m provider --coordinator http://<C-ip>:8000 --port 9001 --data-dir data/providers/p1` | `http://<B-ip>:9001` |
| Everything locally | `python run.py` (module 09) | coordinator + 6 providers on ports 9001–9006 |

The coordinator serves static files:
- `/`: folder `webapp/` (index.html)
- `/webcrypto/`: folder `webcrypto/`
- `/dashboard/`: folder `dashboard/`
- API under `/api/`

The prototype uses no TLS, so it's for a trusted LAN only. The internet setup (`ORACLE-SETUP.md`, 13 Dec) runs the coordinator with HTTPS, in real mode, with a network key (CONTRACT-CHANGES #10). Providers bind `0.0.0.0` so other LAN machines can reach them. The URL a provider registers must be reachable from the coordinator (LAN IP, not `localhost`, when on different machines).

---

## 3. Config: `ROOT/config.json`

`shared/config.py` exposes `load_config() -> dict`. It merges the built-in defaults below, then `config.json` (if present), then the file named in env `BZ_CONFIG` (if set). Missing keys fall back to the defaults. All modules read config through it, except the provider agent (stdlib only), which gets what it needs from CLI flags and `GET /api/clock` / `GET /api/presets`.

```json
{
  "coordinator": {"host": "0.0.0.0", "port": 8000},
  "data_dir": "data",
  "demo_mode": true,
  "clock": {"speed": 360, "start_time": "08:00"},
  "replicas": 3,                  // Oracle: 1 (CONTRACT-CHANGES #14)
  "dynamic_placement": false,     // #14: copies only to hosts online now; standby copies handed back; lost copies re-checked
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
      {"up_to_gb": 100,   "paise_per_gb_month": 30},
      {"up_to_gb": 1000,  "paise_per_gb_month": 25},
      {"up_to_gb": 10000, "paise_per_gb_month": 20},
      {"up_to_gb": null,  "paise_per_gb_month": 18}
    ],
    "payout_paise_per_gb_month": 5,
    "platform_overhead_paise_per_gb_month": 2,
    "hold_pct_while_vetting": 50,
    "demo_billing_scale": 1000
  },
  "compare": {
    "google_one_monthly_paise": [{"gb": 100, "paise": 13000}, {"gb": 2000, "paise": 65000}],
    "b2_usd_per_tb_month": 6.95,
    "inr_per_usd": 87
  },
  "ai": {"enabled": true, "llm_url": "", "llm_model": "", "llm_api_key_env": "BZ_LLM_API_KEY", "min_observations_per_slot": 3},
  "email": {"enabled": false, "smtp_host": "", "smtp_port": 587, "security": "starttls", "ca_file": "", "from": "",
            "timeout_s": 15, "code_ttl_min": 30, "max_tries_per_code": 5, "resend_cooldown_s": 60,
            "sends_per_account_per_hour": 5, "sends_per_source_per_hour": 20,
            "verify_tries_per_account_per_hour": 20, "verify_tries_per_source_per_hour": 60},
  "auth_limits": {"login_fails_per_name": 10, "login_fails_per_source": 10, "login_window_min": 15,
                  "signups_per_source_per_hour": 10}
}
```

**`auth_limits`** (CONTRACT-CHANGES #10): wrong-password and sign-up limits, kept in memory only. `0` turns one off. Raise them for an event where everyone shares one public address.

**Network key** (CONTRACT-CHANGES #10): not in any file. When env `BZ_NETWORK_KEY` is set on the coordinator, adding a host needs it; a host agent sends the value of its own env `BZ_NETWORK_KEY`.

**`email`** (CONTRACT-CHANGES #7): email verification, off by default.
- `security`: `starttls` (port 587), `tls` (port 465) or `none` (only to a mail server on this same computer, by loopback address or `localhost`, and never with an SMTP login). Certificates are always checked; `ca_file` adds a LAN relay's own certificate.
- The SMTP username and password come only from env `BZ_SMTP_USER` / `BZ_SMTP_PASSWORD`, never from a file.
- While `enabled` is true, accounts created from then on can't upload until their email is verified. Older accounts keep working.

**Clock speed 360** means 1 simulated hour = 10 real seconds, so 1 simulated day ≈ 4 minutes. With `demo_mode: false`, speed is forced to 1 and sim time = real time.

**`demo_billing_scale: 1000`** bills 1 MB as if it were 1 GB, so the money counters move visibly during a demo. Every UI that shows money must label it "demo scale". It applies only when `demo_mode` is true.

---

## 4. Conventions

| Thing | Rule |
|---|---|
| IDs | 32 lowercase hex chars (`uuid4().hex`). `file_id` is generated by the **browser** (it's needed to derive the file key). |
| Sim time | ISO 8601 with offset `+05:30` (IST), e.g. `2026-12-18T09:00:00+05:30`. All schedules are IST, which has no DST. |
| Real time | ISO 8601 UTC, e.g. `2026-12-18T03:30:00Z` |
| Sizes | bytes (int). GB = 10^9 bytes for billing. |
| Money | **paise** (₹1 = 100 paise). Floats allowed in the ledger (hourly accruals are fractions of a paisa). |
| JSON | UTF-8. Field names `snake_case`. |
| Binary in JSON | standard base64 with padding, except URL-safe base64 **without padding** in share links and JWK. |
| Errors | HTTP status + body `{"error": {"code": "UPPER_SNAKE", "message": "human text"}}` |
| User auth | `Authorization: Bearer <token>` (from login) |
| Provider auth | `X-Provider-Token: <token>`, issued at provider registration. Used in **both directions**: provider → coordinator calls and coordinator → provider calls. |

**Error codes:**
`BAD_REQUEST`, `UNAUTHORIZED`, `NOT_FOUND`, `EXISTS`, `TOO_LARGE`, `BAD_CONTAINER`, `BAD_HASH`, `NO_PROVIDERS`, `NO_HOLDER_ONLINE`, `OFFLINE`, `INSUFFICIENT_SPACE`, `NOT_DEMO_MODE`, `NOT_IMPLEMENTED`, `INTERNAL`.
Email verification (CONTRACT-CHANGES #7) adds `BAD_CODE` (400), `EMAIL_NOT_VERIFIED` (403), `RATE_LIMITED` (429, with `"retry_after_s"` next to `"error"`) and `EMAIL_UNAVAILABLE` (503).
CONTRACT-CHANGES #10 adds `BAD_NETWORK_KEY` (403), and uses `RATE_LIMITED` for logins and sign-ups too.

---

## 5. Simulated clock

- **The coordinator owns the clock.** `shared/clock.py` defines `SimClock`:
  - `now() -> datetime` (tz-aware IST)
  - `snapshot() -> {"sim_now", "speed", "paused", "real_now"}`
  - `set(speed=None, sim_now=None, paused=None)`
  - `advance(minutes: float)`
- **Start (demo mode):** sim time starts at today's date, `clock.start_time` IST.
- **Providers follow the clock.** Every 2 real seconds they call `GET /api/clock` and compute locally `sim_now + (real_elapsed × speed)`.
- **Weekday index:** Monday = 0 … Sunday = 6.
- **Week slots:** 15-minute slots, so **672 slots per week**. `slot = weekday*96 + (hour*60 + minute)//15`.

---

## 6. Schedules (provider usage times)

Asked **when the provider account is created**: "When is this device usually ON and connected?"

```json
{
  "label": "Office hours",
  "windows": [
    {"days": ["mon","tue","wed","thu","fri"], "start": "09:00", "end": "18:00"},
    {"days": ["sat"], "start": "10:00", "end": "13:00"}
  ]
}
```

**Rules** (enforced by `placement.validate_schedule`):
- **`days`:** a list drawn from `mon tue wed thu fri sat sun`, or exactly `["*"]` for every day.
- **`start` / `end`:** `"HH:MM"` on 15-minute boundaries. Non-aligned values are rounded: start down, end up. `end` may be `"24:00"`.
- **Overnight windows:** if `end <= start` (and end ≠ `"24:00"`), the window runs **overnight** into the next day. Sunday rolls into Monday.
- **Invalid:** `start == end`, no windows, or less than 1 hour per week in total.
- **`label`:** optional. Generated if missing.

**Presets.** File `shared/presets.json` is owned by 02 and served at `GET /api/presets`:

| key | label | windows |
|---|---|---|
| `always` | Always on (24 h) | `*` 00:00–24:00 |
| `morning` | Morning shift 06:00–14:00 | `*` 06:00–14:00 |
| `evening` | Evening shift 14:00–22:00 | `*` 14:00–22:00 |
| `night` | Night shift 22:00–06:00 | `*` 22:00–06:00 |
| `office` | Office hours Mon–Fri 09–18 | mon–fri 09:00–18:00 |
| `student` | Student laptop 17:00–01:00 | `*` 17:00–01:00 |
| `lab` | College lab Mon–Sat 08–17 | mon–sat 08:00–17:00 |

**Coverage of a holder set:**
- `c1` = fraction of the 672 slots where **≥1** holder is scheduled on. Goal: 1.0.
- `c2` = fraction of slots where **≥2** holders are on (extra safety).
- `gaps` = uncovered intervals.
- `expected` = mean over slots of `1 − Π(1 − p_i)`, where `p_i` is holder i's probability of being on in that slot: the AI prediction if available, else 1.0 if scheduled on and 0.0 if not.

**Expected vs unexpected offline:**
- **Expected:** the schedule says off, or we're within `boundary_grace_sim_min` sim minutes of a window edge. Never penalised.
- **Unexpected:** the schedule says on, but there's no heartbeat for `grace_s` real seconds.

---

## 7. Database: SQLite at `data/coordinator.db` (schema owned by 01)

01 creates the tables on startup. Every connection uses `PRAGMA journal_mode=WAL; PRAGMA busy_timeout=5000; PRAGMA foreign_keys=ON`, with `row_factory = sqlite3.Row`. Keep transactions short. Other modules may read and write the tables below, but **only the columns listed as theirs**. They may also create their own tables with a prefix, e.g. `ai_` (11) or `ledger_` (07).

```sql
CREATE TABLE IF NOT EXISTS users(
  id TEXT PRIMARY KEY, name TEXT UNIQUE NOT NULL, kdf_salt TEXT NOT NULL,   -- base64
  auth_hash TEXT NOT NULL,                                                  -- hex sha256(auth_key)
  created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sessions(
  token TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id), created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS providers(
  id TEXT PRIMARY KEY, name TEXT NOT NULL, owner_name TEXT NOT NULL,
  device_type TEXT NOT NULL,                 -- laptop | desktop | phone | server
  url TEXT NOT NULL, token TEXT NOT NULL,   -- url: set at register, moved by heartbeat (CONTRACT-CHANGES #9)
  capacity_bytes INTEGER NOT NULL, used_bytes INTEGER NOT NULL DEFAULT 0,
  schedule_json TEXT NOT NULL, schedule_text TEXT,
  state TEXT NOT NULL DEFAULT 'vetting',     -- vetting | active | suspended | exited     (03 writes, 01 sets exited)
  reputation REAL NOT NULL DEFAULT 0.5,      -- 0..1                                       (03 writes)
  audits_ok INTEGER NOT NULL DEFAULT 0, audits_fail INTEGER NOT NULL DEFAULT 0,         -- (03 writes)
  bad_proofs INTEGER NOT NULL DEFAULT 0,                                                  -- (03 writes)
  last_seen_real TEXT,                       -- updated by heartbeat route (01)
  unexpected_since_sim TEXT,                 -- (03 writes)
  created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS files(
  id TEXT PRIMARY KEY, owner_id TEXT NOT NULL REFERENCES users(id),
  enc_name TEXT NOT NULL, size_cipher INTEGER NOT NULL, sha256 TEXT NOT NULL,
  merkle_root TEXT NOT NULL, leaf_count INTEGER NOT NULL,
  in_staging INTEGER NOT NULL DEFAULT 1,     -- 1 while data/staging/<id>.bz1 exists       (03 clears)
  receipt_json TEXT, receipt_sig TEXT,
  created_sim TEXT NOT NULL, deleted INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS replicas(
  file_id TEXT NOT NULL REFERENCES files(id), provider_id TEXT NOT NULL REFERENCES providers(id),
  status TEXT NOT NULL,                      -- pending | stored | suspect | corrupt | lost | to_remove | removed   (03 writes)
  updated_real TEXT NOT NULL, last_audit_real TEXT,
  PRIMARY KEY(file_id, provider_id));
CREATE TABLE IF NOT EXISTS audits(
  id INTEGER PRIMARY KEY AUTOINCREMENT, file_id TEXT, provider_id TEXT, leaves TEXT,   -- JSON list of leaf indexes
  ok INTEGER, latency_ms INTEGER, reason TEXT, sim_time TEXT, real_time TEXT);         -- (03 writes)
CREATE TABLE IF NOT EXISTS ledger(
  id INTEGER PRIMARY KEY AUTOINCREMENT, sim_time TEXT NOT NULL,
  party TEXT NOT NULL,                       -- user | provider | platform
  party_id TEXT NOT NULL,
  kind TEXT NOT NULL,                        -- charge | earn | hold | release | forfeit
  amount_paise REAL NOT NULL, memo TEXT);                                              -- (07 writes)
CREATE TABLE IF NOT EXISTS events(
  id INTEGER PRIMARY KEY AUTOINCREMENT, type TEXT NOT NULL, sim_time TEXT, real_time TEXT, data_json TEXT);  -- (01 via ctx.emit)
-- Email verification (CONTRACT-CHANGES #7, 01 only). Older databases get these tables on the next start.
CREATE TABLE IF NOT EXISTS email_addr(
  user_id TEXT PRIMARY KEY REFERENCES users(id),
  email_norm TEXT UNIQUE,                    -- the verified address, lowercased; NULL until verified
  verified_real TEXT,                        -- when it was verified; NULL until then
  must_verify INTEGER NOT NULL DEFAULT 0,    -- 1 = made while verification was on: no uploads until verified
  created_real TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS email_tokens(
  token_hash TEXT PRIMARY KEY,               -- hex sha256 of the code; the code itself is never stored
  user_id TEXT NOT NULL REFERENCES users(id),
  email_norm TEXT NOT NULL,                  -- the address the code was sent to
  created_real TEXT NOT NULL, expires_real TEXT NOT NULL,
  tries INTEGER NOT NULL DEFAULT 0,          -- wrong codes entered while this one was open
  used_real TEXT);                           -- set once used; a used code never works again
CREATE TABLE IF NOT EXISTS email_attempts(   -- rate limits only; rows older than a day are deleted
  id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL,   -- send | try
  user_id TEXT NOT NULL, source_hash TEXT NOT NULL,           -- keyed hash of the client address, never the address
  at_real TEXT NOT NULL);
-- The coordinator's own settings (CONTRACT-CHANGES #8, 01 only):
--   fake_salt_key      = random hex key for /api/users/salt stand-ins; never sent anywhere
--   event_names_masked = when names in older stored ledger events were masked (runs once)
CREATE TABLE IF NOT EXISTS coordinator_meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);
```

**Derived statuses.** Compute these; don't store them:
- **Provider `online_now`:** `last_seen_real` within `liveness.grace_s` real seconds.
- **Provider `scheduled_now`:** `placement.is_online(schedule, clock.now())`.
- **Provider `status`:** `exited` / `suspended` if state says so. Otherwise `online` if online_now. Otherwise `offline_expected` if not scheduled_now or `placement.near_boundary(...)`. Otherwise `offline_unexpected`.
- **File `good_copies`:** number of replicas with status `stored`.
- **File `status`:**
  - `staging`: in_staging = 1 and good < replicas
  - `stored`: good ≥ replicas
  - `degraded`: 0 < good < replicas and not in staging
  - `lost`: good = 0 and not in staging

**Replica lifecycle (owned by 03):**
- `pending → stored`: delivered; the provider verified sha256 and Merkle root.
- `stored → suspect`: holder `offline_unexpected`.
- `suspect → stored`: holder back and passes an audit.
- `suspect → lost`: holder still `offline_unexpected` after `lost_after_sim_h` sim hours.
- `stored | suspect → corrupt`: bad proof, or sha256 mismatch on download.
- `corrupt | lost`: repair creates a new `pending` replica elsewhere. The old row goes `to_remove → removed` after a best-effort DELETE.

---

## 8. Coordinator HTTP API (implemented by 01; logic delegated per §11)

All bodies are JSON unless stated. `(U)` = user token required. `(P)` = provider token required. `(demo)` = only when `demo_mode`, else 409 `NOT_DEMO_MODE`.

### Users
| Method + path | Request | Response |
|---|---|---|
| `GET /api/users/salt?name=` | – | `{"salt": b64}`. A name with no account gets a stand-in salt of the same shape that never changes, so this doesn't reveal which accounts exist (CONTRACT-CHANGES #8). 400 if `name` is missing or over 64 characters |
| `POST /api/users/register` | `{"name","salt","auth_key"}` (b64) | 201 `{"user_id","token"}`. Server stores `auth_hash = sha256(base64decode(auth_key)).hex()`. 429 `RATE_LIMITED` after 10 sign-ups from one address in an hour (CONTRACT-CHANGES #10) |
| `POST /api/users/login` | `{"name","auth_key"}` | `{"user_id","token"}`, or 401. 429 `RATE_LIMITED` (with `retry_after_s`) after 10 wrong passwords for that name, or from that address, in 15 minutes; unknown names count the same way (CONTRACT-CHANGES #10) |
| `GET /api/users/me` (U) | – | `{"user_id","name","email_verified","email_hint","email_required","email_service"}`. `email_hint` is like `"a***@example.com"` once verified, else null. `email_required`: this account can't upload until verified. `email_service`: this network can send verification emails (CONTRACT-CHANGES #7) |
| `POST /api/users/email/start` (U) | `{"email"}` | 202 `{"resend_after_s","expires_in_s"}`, the same whether or not another account already verified that address (its owner then gets a warning email instead of a code). 400 `BAD_REQUEST` (not an address), 429 `RATE_LIMITED`, 503 `EMAIL_UNAVAILABLE` (off, not set up, or the mail server failed: nothing is verified) |
| `POST /api/users/email/verify` (U) | `{"code"}` (10 characters; spaces, dashes and small letters are fine) | `{"email_verified": true, "email_hint"}`. 400 `BAD_CODE` (wrong, expired, used, replaced, or 5 wrong tries), 409 `EXISTS` (another account verified that address first), 429 `RATE_LIMITED`, 503 `EMAIL_UNAVAILABLE` (verification is off) |

### Files
| Method + path | Request | Response |
|---|---|---|
| `PUT /api/files/{file_id}` (U) | raw body = BZ1 container (§13). Headers: `Content-Type: application/octet-stream`, `X-Enc-Name: <b64>`, `X-SHA256: <hex of body>` | 201 `FileInfo` + `"receipt"` + `"receipt_canonical"` + `"receipt_sig"` (§14). Errors: 400 `BAD_CONTAINER`/`BAD_HASH`, 403 `EMAIL_NOT_VERIFIED` (CONTRACT-CHANGES #7), 409 `EXISTS`, 413 `TOO_LARGE`, 503 `NO_PROVIDERS` |
| `GET /api/files` (U) | – | `{"files": [FileInfo]}` (own files, not deleted, newest first) |
| `GET /api/files/{id}` (U) | – | `FileInfo` + `"replicas": [{"provider_id","name","status","updated_real"}]` + `"recent_audits": [...]` |
| `GET /api/files/{id}/blob` (U) | – | 200 raw bytes + header `X-Served-By: <provider_id or "staging">`; 503 `NO_HOLDER_ONLINE` with `"next_online_sim"` |
| `POST /api/files/{id}/verify` (U) | – | `{"file_id","checked_sim","holders":[{"provider_id","name","result":"pass\|fail\|offline_expected\|offline_unexpected\|pending","latency_ms"}]}` |
| `DELETE /api/files/{id}` (U) | – | 204 (marks deleted; replicas → `to_remove`) |
| `GET /api/files/{id}/receipt` (U) | – | `{"receipt": {...}, "receipt_canonical": "…", "receipt_sig": b64}` |
| `GET /api/receipt-key` | – | public JWK `{"kty":"EC","crv":"P-256","x","y"}` |
| `GET /api/location-changes?since=<event id>` (U) | – | `{"last_id","changes":[{"id","type","sim_time","real_time","data"}],"files":[FileInfo],"more"}`: the caller's location changes since that event (CONTRACT-CHANGES #2, additive). Also `provider.moved` for a host that holds one of the caller's files; `files` then lists those files with the host's new `url` (#9) |

**`FileInfo`:**
```json
{"file_id":"…","enc_name":"…","size_cipher":12345,"sha256":"…","merkle_root":"…","status":"staging|stored|degraded|lost",
 "created_sim":"…","good_copies":3,"online_copies_now":2,
 "holders":[{"provider_id":"…","name":"Lab-PC-12","device_type":"desktop","url":"http://192.168.1.23:9001",
             "replica_status":"stored","status":"online","scheduled_now":true}],
 "coverage":{"c1":1.0,"c2":0.33,"expected":0.97,"gaps":[]}}
```
- **Location record (CONTRACT-CHANGES #1, additive):** every holder object carries the host's `device_type` and `url` (its LAN address, as in `ProviderInfo`). Device A must keep a local copy of where each of its files is stored. See `SUPREME-README.md` §9, invariant 11.

### Providers
| Method + path | Request | Response |
|---|---|---|
| `POST /api/providers/register` | `{"name","owner_name","device_type","url","capacity_bytes","schedule"?,"schedule_text"?}`. Send `schedule`, or only `schedule_text` if AI is available. `url` is `http(s)://host:port` only: no user, path, query or fragment; a trailing `/` is dropped (#9). Or the word `"relay"` for a host the network can't reach (#11): stored and answered as `relay://<provider_id>`. Header `X-Network-Key` when the network has a key (#10) | 201 `{"provider_id","provider_token","state":"vetting","schedule": normalized}`; 400 if the schedule or `url` is invalid; 403 `BAD_NETWORK_KEY` when env `BZ_NETWORK_KEY` is set on the coordinator and the header is missing or wrong (checked first) |
| `POST /api/providers/{id}/heartbeat` (P) | `{"used_bytes","capacity_bytes","replica_ids":[...],"scheduled_online":bool,"url"?}`. `url` (#9): where the host is now, same rule as register. A different one replaces `providers.url` and emits `provider.moved` | `{"ok":true,"sim_now":"…","url":"…"}` (`url`: the address the network now uses); 400 `BAD_REQUEST` for a bad `url` (nothing recorded) |
| `POST /api/providers/{id}/relay/poll?wait=20` (P) | – (#11, relay hosts only) | `{"tasks":[{"id","method","path","headers","has_body","body_bytes"}]}` as soon as there's work, `[]` after `wait` s (≤ 60); 409 `NOT_RELAY` for a direct host |
| `GET /api/providers/{id}/relay/{task_id}/body` (P) | – | the bytes sent with the task; 404 when finished or timed out |
| `POST /api/providers/{id}/relay/{task_id}/result` (P) | raw body = the host's response body; `X-Relay-Status`; `X-Relay-Headers` (JSON, optional) | `{"ok":true}`; 400 bad status; 404 when finished or timed out |
| `PUT /api/providers/{id}/schedule` (P) | `{"schedule"}` | `{"schedule"}` (stretch: triggers coverage re-check) |
| `POST /api/providers/{id}/exit` (P) | – | `{"ok":true}`: graceful exit. 03 re-homes its replicas, then 01 sets state `exited` and calls `ctx.provider_event(id,"graceful_exit")` |
| `GET /api/providers` | – | `{"providers": [ProviderInfo]}` |

**`ProviderInfo`:**
```json
{"provider_id":"…","name":"Lab-PC-12","owner_name":"Ravi","device_type":"desktop","url":"http://192.168.1.23:9001",
 "state":"vetting|active|suspended|exited","status":"online|offline_expected|offline_unexpected|suspended|exited",
 "reputation":0.62,"schedule":{…},"schedule_label":"Office hours","scheduled_now":true,"online_now":true,
 "used_bytes":0,"capacity_bytes":50000000000,"replicas":4,"audits_ok":12,"audits_fail":0,"earned_paise":12.5,"held_paise":3.1,
 "link":"direct|relay","standby":false}
```
`link` (#11): `relay` when the host connects out to the network (`url` is `relay://<id>`). `standby` (#12): a cloud host that only stores and serves while no other host can (env `BZ_STANDBY_HOSTS`).

### Clock, network, presets, events
| Method + path | Request | Response |
|---|---|---|
| `GET /api/clock` | – | `{"sim_now","speed","paused","real_now","demo_mode"}`. `demo_mode` (#10): hosts read it and refuse their damaging demo switches when it's false |
| `POST /api/clock` (demo) | `{"speed"?, "sim_now"?, "paused"?, "advance_sim_minutes"?}` | snapshot |
| `GET /api/presets` | – | contents of `shared/presets.json` |
| `GET /api/network` | – | `{"clock":{…},"providers":[ProviderInfo],"files":[{"file_id","owner_name","size_cipher","status","good_copies","online_copies_now","holders":[ids],"c1"}],"counters":{"devices","bytes_offered","bytes_stored","files","audits_passed","audits_failed","repairs_done","earned_paise","billed_paise","saved_vs_google_paise"}}`. `files[].owner_name` is the account name **masked**: `a***@example.com`, or `a***` for a plain name (CONTRACT-CHANGES #8) |
| `GET /api/events` | – | Server-Sent Events (§10) |

### Ledger (logic in 07)
- `GET /api/ledger/summary` → `ledger.summary(ctx)`, with each `users[].name` masked like `/api/network` (CONTRACT-CHANGES #8). Internal callers of `ledger.summary` still get the real names.
- `GET /api/ledger/quote?gb=1200` → `ledger.quote(gb, config)`

### AI (logic in 11; 501 `NOT_IMPLEMENTED` if the module is missing or disabled)
- `POST /api/ai/parse-schedule` `{"text"}` → `{"schedule","source":"llm|rules","confidence","explanation"}`
- `GET /api/ai/predictions` → `{"providers": {"<id>": {"slots":[672 floats],"observations":int,"summary":"…"}}}`

### Demo controls (demo)
- `POST /api/demo/providers/{id}/{action}`, with `action ∈ offline | online | tamper | bitrot | wipe`. The coordinator forwards to the provider's `POST /demo/{action}` with its token and returns the provider's answer.

### Share links (built: CONTRACT-CHANGES #13)
- `POST /api/files/{id}/share` (U) → 201 `{"share_token"}` (owner only; a new token each time)
- `DELETE /api/files/{id}/share` (U) → `{"ok":true,"revoked":n}` (turns off every link to the file)
- `GET /api/share/{file_id}?t=<share_token>` → `{"file_id","enc_name","size_cipher"}`
- `GET /api/share/{file_id}/blob?t=<share_token>` → bytes. The decryption key travels only in the link's `#fragment` (§13).
- A wrong token, an unknown or deleted file and a turned-off link all answer 404. Only `sha256(token)` is stored.

---

## 9. Provider HTTP API (implemented by 04, stdlib only)

Every endpoint except `GET /` and `GET /health` requires `X-Provider-Token`.

When the device is **"off"** (outside its schedule while enforcing it, or forced offline by demo), all data endpoints answer **503 `OFFLINE`** and no heartbeats are sent. `/health` and `/demo/*` keep working.

| Method + path | Request | Response |
|---|---|---|
| `GET /` | – | Small HTML status page (name, on/off, schedule, replicas, used space) |
| `GET /health` | – | `{"provider_id","name","url","on":bool,"scheduled_online":bool,"forced":null\|"offline","sim_now","used_bytes","capacity_bytes","replicas":int}` |
| `PUT /replicas/{file_id}` | raw bytes. Headers `X-SHA256`, `X-Merkle-Root` | 201 `{"stored_bytes"}`, or 200 if the identical replica already exists. 400 `BAD_HASH` if sha256 or root mismatch. 507 `INSUFFICIENT_SPACE`. 503 `OFFLINE`. |
| `GET /replicas/{file_id}` | – | raw bytes; 404; 503 |
| `DELETE /replicas/{file_id}` | – | 204 (also 204 if already gone) |
| `POST /audit` | `{"file_id","leaves":[int,...],"nonce":"hex"}` | `{"file_id","nonce","items":[{"leaf":i,"leaf_b64":"…","proof":[["L","hex"],…]}]}`. Must answer within `audit.deadline_s`. 404 if missing. |
| `POST /demo/offline` / `POST /demo/online` | – | forced off / back to following the schedule. Works on every network (AROM Host's Pause uses it) |
| `POST /demo/tamper` | – | Overwrites **one random replica entirely** with random bytes of the same size ("ransomware"). Returns `{"file_id"}` |
| `POST /demo/bitrot` | – | Flips 1 byte in ~2% of the leaves of one random replica. Returns `{"file_id"}` |
| `POST /demo/wipe` | – | Deletes all replicas. Returns `{"deleted":n}` |

**Demo mode only (CONTRACT-CHANGES #10):** `tamper`, `bitrot` and `wipe` answer 409 `NOT_DEMO_MODE` unless the coordinator's last `GET /api/clock` said `"demo_mode": true`. A host that hasn't heard that yet refuses them too.

**Storage on disk:** `<data-dir>/replicas/<file_id>.bz1`, plus `<file_id>.leaves` (concatenated 32-byte leaf hashes, so proofs are fast). Identity lives in `<data-dir>/provider.json` with `{provider_id, provider_token, name, coordinator, schedule, capacity_bytes}`.

**Leaf data must come from the `.bz1` file.** Proofs may use the cached `.leaves` sidecar for sibling hashes, but each leaf's **bytes** are read from the `.bz1` file. That way tampering is caught when the coordinator hashes the returned leaf.

---

## 10. Events (Server-Sent Events at `GET /api/events`)

Each event looks like this:

```
id: <events.id>
event: <type>
data: {"type":"<type>","sim_time":"…","real_time":"…","data":{…}}

```
The `id:` line is additive (CONTRACT-CHANGES #2). Browsers resend it as `Last-Event-ID` on reconnect.

The stream also sends a `: ping` comment every 15 s. Every emitted event is stored in the `events` table. On connect, the stream replays the last 50 events.

| type | data |
|---|---|
| `clock.tick` | `{"sim_hour":"…"}` (once per sim hour) |
| `provider.registered` | `ProviderInfo` |
| `provider.status` | `{"provider_id","status","previous"}` (whenever the derived status changes) |
| `provider.state` | `{"provider_id","state","reason"}` (vetting → active, suspended, exited) |
| `provider.moved` | `{"provider_id","name","url","previous_url"}` (a heartbeat brought a new address, CONTRACT-CHANGES #9) |
| `file.uploaded` | `{"file_id","owner_id","size_cipher","holders":[ids],"coverage":{…}}` |
| `file.status` | `{"file_id","status","good_copies","online_copies_now"}` |
| `replica.stored` | `{"file_id","provider_id"}` |
| `replica.pending` | `{"file_id","provider_id","reason"}` |
| `replica.failed` | `{"file_id","provider_id","status":"corrupt\|lost\|suspect","reason"}` |
| `audit.result` | `{"file_id","provider_id","ok","latency_ms","leaves":[…],"reason"}` |
| `repair.started` | `{"file_id","lost_provider_id","new_provider_id","source":"staging\|<provider_id>"}` |
| `repair.done` | `{"file_id","new_provider_id","coverage":{…}}` |
| `placement.gap` | `{"file_id","gaps":[…]}` (coverage below `coverage.warn_below`) |
| `ledger.entry` | `{"party","party_id","kind","amount_paise","memo"}` (aggregate hourly: one per party per hour). For a user, `memo` starts with the masked account name (CONTRACT-CHANGES #8), because `/api/events` needs no login |
| `ai.insight` | `{"provider_id","summary"}` (e.g. "says 09–18, usually off after 16:00") |

---

## 11. In-process Python interfaces

### 11.1 `coordinator/context.py` (01): `CoordinatorContext`

The context is passed to every background function.

```python
class CoordinatorContext:
    config: dict                      # load_config()
    data_dir: pathlib.Path            # ROOT/data
    staging_dir: pathlib.Path         # ROOT/data/staging   (file = <file_id>.bz1)
    clock: "shared.clock.SimClock"
    http: "httpx.AsyncClient"         # shared client; pass timeout per request
    def db(self) -> sqlite3.Connection: ...          # NEW connection each call (WAL, busy_timeout, Row factory); caller closes
    def emit(self, type: str, data: dict) -> None: ...                # store + broadcast SSE; safe from any task/thread
    def provider_status(self, row) -> str: ...                        # derived status per §7
    def provider_event(self, provider_id: str, kind: str, detail: str = "") -> None: ...
        # kind: promoted | suspended | graceful_exit | tamper | bad_proof → emits provider.state and calls ledger.on_provider_event if ledger is installed
    def predicted(self) -> dict[str, list[float]] | None: ...
        # ai_availability.predicted_slots(self) if installed and enabled, else None. Pass it to placement.choose_holders(predicted=...)
    def placement_candidates(self, size_bytes: int, exclude: set[str] = frozenset()) -> list[dict]: ...
        # providers with state vetting|active and free space ≥ size, as placement candidate dicts (§11.2); used by 01 (upload) and 03 (repair)
```

### 11.2 `placement` (02): pure functions, stdlib only, no DB access

```python
SLOTS_PER_WEEK = 672
def validate_schedule(schedule: dict) -> dict            # normalized copy, or raise ValueError("human message")
def schedule_slots(schedule: dict) -> list[bool]          # len 672, slot 0 = Monday 00:00 IST
def is_online(schedule: dict, sim_dt: datetime) -> bool
def near_boundary(schedule: dict, sim_dt: datetime, minutes: int = 15) -> bool
def next_change(schedule: dict, sim_dt: datetime) -> datetime | None   # next on/off switch; None for always-on
def next_online(schedule: dict, sim_dt: datetime) -> datetime | None
def coverage(schedules: list[dict], probs: list[list[float]] | None = None) -> dict
    # {"c1","c2","expected","gaps":[{"day":"mon","start":"02:00","end":"05:00"}],"per_hour":[int]*168}
def choose_holders(candidates: list[dict], size_bytes: int, replicas: int = 3,
                   keep: list[str] | None = None, predicted: dict[str, list[float]] | None = None,
                   max_vetting: int = 1) -> dict
    # candidates: [{"id","state","free_bytes","schedule","reputation","owner_name"}]
    # returns {"holders":[ids incl. keep], "c1","c2","expected","gaps","warning": str|None}
```

### 11.3 `integrity` (03), plus `shared/merkle.py`

```python
async def run_background(ctx) -> None          # starts: audit loop, liveness loop, delivery+repair loop; runs forever
async def deliver_now(ctx, file_id: str) -> None   # push pending replicas to holders that are on right now (called after upload)
async def verify_file(ctx, file_id: str) -> dict   # fresh audit of every holder → body of POST /api/files/{id}/verify
async def fetch_replica(ctx, file_id: str) -> tuple[bytes, str] | None
    # bytes + provider_id from an online 'stored' holder, sha256-checked (a mismatch marks it corrupt and tries the next); None if none
async def request_exit(ctx, provider_id: str) -> None   # re-home this provider's replicas (graceful exit)
def make_receipt(ctx, file_id: str) -> tuple[dict, str]   # (receipt dict, signature b64) per §14; stores it in files table
def receipt_public_jwk(ctx) -> dict
```

### 11.4 `ledger` (07)

```python
def on_sim_hour(ctx, hour_start: datetime) -> None       # accrue 1 sim hour of charges/earnings (01 calls once per sim hour, in order)
def on_provider_event(ctx, provider_id: str, kind: str) -> None   # graceful_exit → release holds; suspended|tamper|bad_proof → forfeit holds
def summary(ctx) -> dict
    # {"demo_scale": int, "users":[{"user_id","name","stored_bytes","billed_paise","monthly_estimate_paise"}],
    #  "providers":[{"provider_id","name","earned_paise","held_paise","forfeited_paise"}],
    #  "platform":{"billed_paise","paid_paise","margin_paise"}}
def quote(gb: float, config: dict) -> dict
    # {"gb","ours_paise","breakdown":[{"band","gb","paise"}],"google_one_paise"|None,"google_plan","b2_paise","cost_to_us_paise","margin_paise"}
```

### 11.5 `ai_availability` (11, optional)

01 imports it inside `try/except ImportError`.

```python
def parse_schedule_text(text: str, config: dict) -> dict   # {"schedule","source":"llm|rules","confidence":0..1,"explanation"}
async def run_background(ctx) -> None                     # every sim 15 min: record per provider whether it was online
def predicted_slots(ctx) -> dict[str, list[float]]        # provider_id → 672 probabilities (only when enough observations)
def insights(ctx) -> dict[str, str]                       # provider_id → one-line summary
```

### 11.6 Working without the other modules (parallel development)

- **01** must start and serve the API even if `placement`, `integrity`, `ledger` or `ai_availability` are missing. It uses tiny fallbacks in `coordinator/fallbacks.py`:
  - first 3 providers as holders
  - mark replicas stored after a successful PUT
  - zero money
- **06 and 08** develop against mock JSON in their own folder until 01 is running.
- **04** imports `shared/merkle.py`. If it doesn't exist yet, write a temporary copy at `provider/_merkle_tmp.py` from §12 and delete it once 03 delivers.

---

## 12. Merkle proofs: `shared/merkle.py` (03; used by 01, 03, 04)

- **Leaves:** the data split into `leaf_size` = 1024-byte chunks. The last chunk may be shorter. Data must be non-empty.
- **Hashing:** leaf hash = `SHA256(0x00 || chunk)`. Inner node = `SHA256(0x01 || left || right)`.
- **Odd node:** if a level has an odd count, the **last node is promoted unchanged**. It is not duplicated.
- **Root:** lowercase hex.
- **Proof** for leaf i: a list of `[side, hex]` from the bottom up.
  - `"L"` = the sibling is on the left: `parent = H(0x01 || sibling || current)`.
  - `"R"` = the sibling is on the right.
  - A level where the current node was promoted contributes **no entry**.

```python
def leaf_hashes(data: bytes, leaf_size: int = 1024) -> list[bytes]
def root_from_leaf_hashes(leaves: list[bytes]) -> str                 # hex
def merkle_root(data: bytes, leaf_size: int = 1024) -> tuple[str, int]  # (root_hex, leaf_count)
def merkle_proof(leaves: list[bytes], index: int) -> list[list[str]]
def verify_proof(root_hex: str, index: int, leaf_bytes: bytes, proof: list[list[str]]) -> bool
```

**Test vectors** (must match exactly):

| case | data (Python) | leaves | root |
|---|---|---|---|
| 1 | `b"backslash zero"` | 1 | `a3b8e31de1d1a2994ad32fd1e09d5a106806cc01c1f948ff43d3edba755d3fde` |
| 3 | `bytes(i % 251 for i in range(2600))` | 3 | `d0acec7643d037994dc83798d44f8b65a6ae114d0282195a188ed9b3801b935a` |
| 5 | `bytes(i % 7 for i in range(4097))` | 5 | `df8468ffe9cf36c2821e3fbe62af3ab6c3a42b15ab04b7209a2c650238c9ddc6` |

**Proofs:**
- Case 3, leaf 0:
  ```
  [["R","c6e702d49ba0529906bb6348c03dc1238404529f90d001ffe7c3addbf54ccd81"],
   ["R","97f90089589e41cc44f2fc4745185b08ea004e2248cb0a35bc9aa97aaa1c499d"]]
  ```
- Case 3, leaf 2:
  ```
  [["L","99007acf42ce9d9396e48147c28256b05bfa2c8f8a4f331415ecec7eb42e36ff"]]
  ```
- Case 5, leaf 4:
  ```
  [["L","79934e6b63406a89afc1046f2a7c7ca26fa7db30245ad73072ddc98066a952bd"]]
  ```

---

## 13. Encryption and the BZ1 container (05 implements; 06 uses; 01 validates the structure only)

### Keys (all in the browser; the server never sees `password`, `master`, `enc_key` or file keys)

```
master    = PBKDF2-HMAC-SHA256(NFKC(password) as UTF-8, salt = 16 random bytes per user, 600000 iterations, 32 bytes)
auth_key  = HKDF-SHA256(ikm = master,  salt = empty, info = "bz/auth/v1", 32 bytes)   → sent (b64) at register/login
enc_key   = HKDF-SHA256(ikm = master,  salt = empty, info = "bz/enc/v1",  32 bytes)   → never leaves the browser
file_key  = HKDF-SHA256(ikm = enc_key, salt = file_id as 16 raw bytes (hex-decoded), info = "bz/file/v1", 32 bytes) → AES-256-GCM key
```

**KDF test vector:**

| Input / output | Value |
|---|---|
| password | `correct horse battery staple` |
| salt | `000102030405060708090a0b0c0d0e0f` |
| master | `ef177144eec9420cbc1093d2a8b344a92bc506d0d4ec9c028dd19f8324d8c1e6` |
| auth_key | `41e5328a73837c331567e82031183e425d8300a5a5b98a07b69225a7aa44e365` |
| sha256(auth_key) | `ca38260335e43f6a47a5fb974381fe6620f140185f18b6654efc426a3744392e` |
| enc_key | `5e1de923feefbb14019a933d4056bdc3d8134d8f393d678d394eeb8b537ad06b` |
| file_id | `00112233445566778899aabbccddeeff` |
| file_key | `33f430f451c17d135138df14f58ed6e77cfa0ab7c6e471ab1d803b95848c8d66` |

### Container layout ("BZ1")

```
Header (32 bytes):
  0..3   magic  "BZ1\0"  (0x42 0x5A 0x31 0x00)
  4      version = 1
  5      flags: bit0 = payload was gzip-compressed before encryption
  6..7   reserved 0
  8..11  chunk_size  u32 big-endian (default 1048576)
  12..19 plain_len   u64 big-endian (length of the (compressed) plaintext stream)
  20..23 chunk_count u32 big-endian  (= max(1, ceil(plain_len / chunk_size)))
  24..31 reserved 0
Then chunk_count records:  nonce (12 random bytes) || AES-256-GCM(file_key, nonce, chunk_plaintext, AAD) (ciphertext || 16-byte tag)
  AAD for chunk i = header (32 bytes) || u32be(i)
  chunk i plaintext length = chunk_size, except the last one (plain_len − (n−1)·chunk_size; may be 0 only if plain_len = 0)
Total length = 32 + Σ (12 + len_i + 16)
```

- **Coordinator check (01):** it can't decrypt, but must check the magic, version, and that the total length matches the header. Otherwise it returns 400 `BAD_CONTAINER`.
- **File name:** `enc_name = b64( nonce(12) || AES-GCM(file_key, nonce, UTF-8 name, AAD = "bz/name/v1") )`
- **Compression:** gzip via `CompressionStream` before encryption. Skip it (flag bit0 = 0) for already-compressed types: jpg, png, gif, webp, mp4, mkv, mp3, zip, rar, 7z, gz.
- **Share link (#13):** `http://<C>/#/share/<file_id>/<base64url(file_key raw)>/<share_token>`. Derive `file_key` with `deriveBits` so the raw bytes can be exported.
- **Python reference:** 05 ships `webcrypto/reference/bz_reference.py` (uses `cryptography`). It implements the same KDF + container, so 10 can test end-to-end without a browser.

---

## 14. Storage receipts (03 signs; 05 verifies in the browser)

- **Contents:** strings, integers and lists of strings only. **No floats**, so JS and Python can never disagree on formatting.
  ```
  {"v":1,"file_id","owner_id","size_cipher","sha256","merkle_root","leaf_size","leaf_count",
   "holders":[sorted provider_ids],"coverage_bp","issued_sim"}
  ```
  `coverage_bp` = c1 in basis points, an integer 0–10000.
- **Canonical string:** `canonical = json.dumps(receipt, sort_keys=True, separators=(",", ":"), ensure_ascii=False)`. The signature covers `canonical.encode("utf-8")`.
- **The server always sends the exact canonical string** next to the parsed receipt: `"receipt"`, `"receipt_canonical"`, `"receipt_sig"`. The browser verifies the signature over `receipt_canonical`, then checks that `JSON.parse(receipt_canonical)` has the same `file_id`, `sha256` and `merkle_root` as the file it holds. The browser never re-serializes JSON itself.
- **Signature:** ECDSA P-256 with SHA-256. Encode as **raw r‖s, 64 bytes** (IEEE P1363, the format WebCrypto expects), then base64. Python's `cryptography` gives DER, so convert with `decode_dss_signature` and 32-byte big-endian r and s.
- **Key:** stored at `data/receipt_key.pem`, created on first start. Public key served as a JWK at `GET /api/receipt-key`.
- **Storage:** `receipt_json` in the `files` table holds the canonical string.

---

## 15. Money rules (07)

- **Billing unit:** GB = 10^9 bytes × `demo_billing_scale` (demo mode only).
- **User charge per sim hour:**
  - Take the user's stored bytes: `size_cipher` of their non-deleted files whose status ≠ lost.
  - Price them with the tiered monthly rates (bands are cumulative, like income tax), then ÷ 720 (30-day month).
  - Record one `charge` row per user per hour.
- **Provider earning per sim hour:**
  - Base: bytes of its replicas with status `stored` × `payout_paise_per_gb_month` / 720.
  - Only counts if the provider is `online` **or** `offline_expected`. Nothing while `offline_unexpected`.
  - **Vetting providers:** `hold_pct_while_vetting`% is recorded as `hold`, the rest as `earn`.
  - **Graceful exit:** all holds become `release`.
  - **Suspended / tamper / bad proof:** all holds become `forfeit`.
- **Platform margin:** charges − (earn + release). Holds are owed money, not margin.
- **3 copies make storage 3× more expensive for us.** At 5 paise/GB-month payout, cost = 3 × 5 + 2 overhead = 17 paise per user-GB-month. The 18-paise top tier keeps a small margin. **These numbers are placeholders for the team to decide.**
- **Google One comparison:** the smallest listed plan ≥ the GB requested (100 GB → ₹130, 2 TB → ₹650; monthly list prices). Above 2 TB, report "no single plan".
- **B2 comparison:** `$6.95/TB-month × inr_per_usd`. Verify all external prices before the pitch.

---

## 16. Main flows

**Upload:**
1. **Browser:**
   - Make `file_id`.
   - Derive `file_key`.
   - gzip (unless already compressed), then encrypt in BZ1.
   - Encrypt the name.
   - Compute sha256.
   - `PUT /api/files/{file_id}`.
2. **01, receive:**
   - Check the container and sha256.
   - Write `data/staging/<id>.bz1`.
   - Compute `merkle_root` (`shared/merkle.py`).
3. **01, place:**
   - Build the candidates from providers whose state is `vetting`/`active` and who have space.
   - Call `placement.choose_holders` with AI predictions if available.
   - Insert the `files` row and 3 `pending` replicas.
   - Emit `file.uploaded` (and `placement.gap` if `c1 < warn_below`).
4. **01, deliver:**
   - `await integrity.deliver_now(ctx, id)`.
   - `integrity.make_receipt(ctx, id)`.
   - Respond 201.
5. **03, background:**
   - Delivers still-pending replicas when their holders come on.
   - Once 3 are stored, deletes the staging file and sets `in_staging = 0`.

**Download:**
1. `GET /api/files/{id}/blob` → `integrity.fetch_replica` (sha256-checked).
2. If no holder answers: serve from staging if it's still there, else 503 with `next_online_sim` (from `placement.next_online` over the holders).
3. The browser decrypts.

**Repair** (03 loop, every `repair.interval_s`). For each file with `good_copies < replicas`:
1. Choose a replacement with `placement.choose_holders(candidates, size, keep=[good holders])`.
2. Source the data: staging, else `fetch_replica`.
3. `PUT` it to the new holder → `pending` → `stored`.
4. Emit `repair.started` / `repair.done`.

**Audit** (03 loop, every `audit.interval_s`):
1. Pick up to `batch` stored replicas whose holder is `online` and `scheduled_now`.
2. `POST /audit` with `leaves_per_audit` random leaves.
3. Verify each proof against the file's `merkle_root` with `shared/merkle.verify_proof`.
4. Record the result and update reputation (`r = (1-α)·r + α·x`, x = 1 pass / 0 fail).
5. A bad proof makes the replica `corrupt`: `bad_proofs += 1` and `ctx.provider_event(id,"bad_proof")`.
6. `suspend_after_bad_proofs` → suspended. 10 passes and no fails while vetting → active (`promoted`).

---

## 17. Definition of done (every module)

1. Your code lives only in your folder (plus the shared files you own).
2. It runs with Python 3.12 on Windows from ROOT, following §2.
3. Your module's tests pass (`python -m unittest discover -s <your_folder> -p "test_*.py"`, or the browser test page for 05).
4. Your module README has a **"Status"** section saying what works, what doesn't, how to run it, and how to test it.
5. Any contract deviation is written in `CONTRACT-CHANGES.md`.
