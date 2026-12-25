# Module 01: Coordinator core

| | |
|---|---|
| **Model** | Sonnet 5.5 |
| **Effort** | high |
| **Priority** | Core |
| **Time budget** | 2–3 h |
| **Depends on** | `CONTRACT.md` only. Other modules plug in later; use fallbacks until they exist. |

## Read first
1. `../README.md`, for the big picture.
2. `../CONTRACT.md`. **All of it**, especially §2–§11, §13 (container check) and §16 (flows).

## Your job
Build the central server (**C**). It does four things:
1. Owns the database, the simulated clock, the event stream and **every HTTP route** in CONTRACT §8.
2. Hands the hard logic to other modules: placement (02), integrity (03), ledger (07) and ai_availability (11).
3. Serves the browser apps.
4. Starts the background loops.

## You own (create and edit only these)
- `coordinator/` (Python package: `__init__.py`, `__main__.py`, and everything below)
- `shared/__init__.py`, `shared/config.py`, `shared/clock.py`
- `ROOT/requirements.txt`: `fastapi`, `uvicorn`, `httpx`, `cryptography`, one per line, no pins
- `ROOT/config.json`: exactly the defaults in CONTRACT §3

**Don't edit:** `placement/`, `integrity/`, `shared/merkle.py`, `shared/presets.json`, `provider/`, `webcrypto/`, `webapp/`, `ledger/`, `dashboard/`, `launcher/`, `tests/`, `ai_availability/`, `pitch/`.

## Suggested files
```
coordinator/__main__.py    CLI: --host --port --config ; runs uvicorn on create_app()
coordinator/app.py         create_app(): FastAPI + lifespan (init DB, ctx, background tasks), routers, static mounts
coordinator/context.py     CoordinatorContext (CONTRACT §11.1)
coordinator/db.py          schema (CONTRACT §7, copy verbatim), connect(), small query helpers
coordinator/events.py      event bus + SSE endpoint
coordinator/views.py       build FileInfo / ProviderInfo / network snapshot (CONTRACT §8 shapes)
coordinator/container.py   BZ1 structure check (CONTRACT §13)
coordinator/fallbacks.py   stand-ins used when placement/integrity/ledger are not installed
coordinator/routes_users.py, routes_files.py, routes_providers.py, routes_system.py (clock, presets, network, events, ledger, ai, demo)
shared/config.py           load_config()
shared/clock.py            SimClock
```

## Requirements

### Config and clock
1. **`load_config()`** merges, in order:
   - the built-in defaults (the dict in CONTRACT §3)
   - `ROOT/config.json`
   - the file in env `BZ_CONFIG`

   Merge nested dicts recursively. If `demo_mode` is false, force `clock.speed = 1`.
2. **`SimClock`:**
   - Make it thread-safe.
   - IST = `timezone(timedelta(hours=5, minutes=30))`. **Don't use `zoneinfo`**: Windows has no tzdata by default.
   - Start = today at `clock.start_time` IST (demo) or real now.
   - `advance(minutes)` moves sim time forward.
   - `paused` freezes sim time.
   - `snapshot()` returns the exact shape of `GET /api/clock`.

### Database and context
3. **DB:** create the tables from CONTRACT §7 at startup with `CREATE TABLE IF NOT EXISTS`. `ctx.db()` returns a connection **no other caller is using** (pooled) with WAL, `busy_timeout=5000`, `foreign_keys=ON` and `row_factory=sqlite3.Row`. Callers close it. Store ISO strings exactly as CONTRACT §4 says.
4. **Context:** implement `CoordinatorContext` exactly per CONTRACT §11.1.
   - **`emit(type, data)`:**
     - Insert into `events`.
     - Push to every SSE subscriber. Use `loop.call_soon_threadsafe` so it works from threads too.
     - Never block or raise.
   - **`provider_status(row)`** implements the CONTRACT §7 rules. Use `placement.is_online` / `near_boundary` (fallback: treat every provider as scheduled 24 h).
   - **`provider_event`** emits `provider.state` and calls `ledger.on_provider_event` if ledger is importable.
   - **`predicted()`** calls `ai_availability.predicted_slots(self)` if the module is importable and `config.ai.enabled`, else returns `None`.
   - **`placement_candidates(size, exclude)`** returns dicts `{"id","state","free_bytes","schedule","reputation","owner_name"}`.
5. **Optional modules:** import `placement`, `integrity`, `ledger`, `ai_availability` inside `try/except ImportError`. Log which are missing and use `fallbacks.py`:
   - **placement:** first `replicas` eligible providers; coverage `{"c1":1,"c2":0,"expected":1,"gaps":[]}`.
   - **integrity:** `deliver_now` PUTs to holders synchronously and marks `stored` on 2xx. `fetch_replica` GETs from the first holder. `verify_file` returns `pending` for all. `make_receipt` returns an unsigned receipt and an empty signature. No background loops.
   - **ledger:** zeros everywhere. **ai:** 501 `NOT_IMPLEMENTED`.
   - **Merkle:** if `shared.merkle` is missing, compute the root with a local copy of the CONTRACT §12 algorithm in `fallbacks.py`.

### Routes (CONTRACT §8, exact paths, shapes and error codes)

**Users**
6. **Register:** store `auth_hash = sha256(b64decode(auth_key)).hex()`. **Login:** compare with `hmac.compare_digest`. Tokens come from `secrets.token_urlsafe(32)` and are stored in `sessions`.
6b. **Email verification (CONTRACT-CHANGES #7, `email_verify.py` + `routes_email.py`):** `GET /api/users/me`, `POST /api/users/email/start`, `POST /api/users/email/verify`. Off unless `email.enabled`; the rules are in #7.

**Files: upload**
7. **`PUT /api/files/{file_id}`:**
   - **Check:** `file_id` is 32 hex chars; the token is valid; `Content-Length` ≤ `max_file_mb`.
   - **Stream** the body to `data/staging/<id>.bz1.part` while computing sha256. Compare with `X-SHA256`.
   - **Container check:** run the BZ1 structure check on the file (header magic/version; total length matches).
   - **Finish:** rename to `.bz1` and compute `merkle_root`/`leaf_count`.
   - **Place:** `placement.choose_holders(ctx.placement_candidates(size), size, config.replicas, predicted=ctx.predicted(), max_vetting=config.vetting.max_vetting_holders_per_file)`.
   - **No eligible providers:** delete the staging file and return 503 `NO_PROVIDERS`.
   - **Record:** insert the `files` row and one `pending` replica per holder. Emit `file.uploaded` (+ `placement.gap` if `c1 < coverage.warn_below`).
   - **Deliver and sign:** `await integrity.deliver_now(ctx, id)`, then `integrity.make_receipt(ctx, id)`.
   - **Respond** 201 with `FileInfo` + `receipt`, `receipt_canonical`, `receipt_sig`.
   - **Location record:** in every `FileInfo` (upload, list, details), each holder object includes the provider's `device_type` and `url` (`CONTRACT-CHANGES.md` #1), so device A can store where its copies are.

**Files: download, verify, delete**
8. **`GET /api/files/{id}/blob`:**
   - Only the owner may download.
   - Try `integrity.fetch_replica`. If that fails and `in_staging`, stream the staging file with `X-Served-By: staging`.
   - Otherwise return 503 `NO_HOLDER_ONLINE` with `next_online_sim` = the earliest `placement.next_online` among the holders.
9. **`POST /api/files/{id}/verify`** → `await integrity.verify_file(ctx, id)`.
10. **`DELETE /api/files/{id}`** sets `deleted=1` and every replica to `to_remove`. The 03 loop does the actual deletes.
10b. **`GET /api/location-changes?since=`** (`CONTRACT-CHANGES.md` #2): read the `events` table for `id > since` and types `repair.started`, `repair.done`, `replica.stored`, `replica.failed`, `file.status`. Keep only those whose `data.file_id` is the caller's own, non-deleted file. Return them oldest first (max 500, `more` if there are more), plus the current `FileInfo` of each affected file and `last_id`. Without `since`: empty lists and the newest event id.

**Providers**
11. **Register:**
    - **Schedule:** `placement.validate_schedule(schedule)`. If only `schedule_text` is given and AI is installed, use `ai_availability.parse_schedule_text`.
    - **Save:** new id + token, state `vetting`, reputation `config.reputation.start`. Emit `provider.registered`.
    - **Return** the normalized schedule.
12. **Heartbeat:** check the token; update `last_seen_real` and `used_bytes`. Return `sim_now`.
12b. **Relay hosts (CONTRACT-CHANGES #11, `coordinator/relay.py`):** a host that registers or heartbeats with `url: "relay"` is stored as `relay://<id>`. `ctx.http` (`HostHttp`) sends every call for a `relay://` address to the relay hub instead of the internet: the host's long poll (`POST /api/providers/{id}/relay/poll`) picks it up, fetches any body (`GET .../relay/{task}/body`) and posts the answer (`POST .../relay/{task}/result`). A host that hasn't polled in 45 s fails at once, like a refused connection.
12c. **Standby hosts (CONTRACT-CHANGES #12):** hosts named in env `BZ_STANDBY_HOSTS` (ids or names, comma-separated) or config `standby_hosts` are left out of placement while a main host is online with room, and serve downloads only when no main holder answers.
13. **Exit:** check the token, then start a background task:
    - `await integrity.request_exit(ctx, id)`
    - set state `exited`
    - `ctx.provider_event(id, "graceful_exit")`

**Clock, presets, network, events**
14. **`GET /api/presets`** returns `shared/presets.json`. If it doesn't exist yet, return the CONTRACT §6 presets from a built-in copy.
15. **`GET /api/network`** returns the exact shape in CONTRACT §8.
    - **`saved_vs_google_paise`:** for each user, `quote(stored GB)`'s Google price minus ours, summed (0 without ledger).
    - **`earned_paise` / `billed_paise`:** from `ledger.summary`.
16. **`GET /api/events` (SSE):**
    - Use `StreamingResponse` with `media_type="text/event-stream"` and the headers `Cache-Control: no-cache` and `X-Accel-Buffering: no`.
    - Replay the last 50 events on connect and send `: ping` every 15 s.
    - Start every message with `id: <events.id>` (`CONTRACT-CHANGES.md` #2), so `ctx.emit` must know the inserted row id before pushing.

**Demo**
17. **`POST /api/clock`, `POST /api/demo/providers/{id}/{action}`:** demo mode only. Forward demo actions with the provider's token and a 3 s timeout, and relay the provider's answer.

### Background, static files, CORS
18. **Background tasks** (start in lifespan; restart a crashed loop after logging it):
    - **Clock tick loop**, every 0.5 s real: when sim time crosses an hour boundary, call `ledger.on_sim_hour(ctx, hour_start)` once per crossed hour, in order (max 48 at once), and emit `clock.tick`.
    - **Status watcher**, every 1 s: recompute each provider's derived status. Emit `provider.status` when it changes.
    - **Module loops:** `integrity.run_background(ctx)` and `ai_availability.run_background(ctx)` if installed.
19. **Static mounts** (after the API routers, only if the folder exists):
    - `webapp/` at `/` (html=True)
    - `webcrypto/` at `/webcrypto`
    - `dashboard/` at `/dashboard` (html=True)
20. **CORS:** allow all origins (LAN prototype).
21. **`__main__`:** `python -m coordinator --port 8000`. Print the LAN URL: find your IP with a UDP socket "connect" to 8.8.8.8 (no packet is sent).
22. **HTTPS:** accept optional `--ssl-certfile` / `--ssl-keyfile` and pass them to uvicorn.
    - **Why:** browsers only allow Web Crypto on HTTPS or `localhost`. Teammates' laptops opening `http://<lan-ip>:8000` can't encrypt without it.
    - **Who uses it:** module 09 generates the certificate.
    - **Also:** print `https://` URLs when it's enabled.

## Tests (`coordinator/test_coordinator.py`, unittest + FastAPI TestClient, temp data dir via `BZ_CONFIG`)
- Register and log in a user; wrong `auth_key` → 401.
- Upload a **structurally valid** BZ1 container. Build a 32-byte header plus 1 chunk of `12 + n + 16` random bytes; it doesn't need to decrypt. With no providers → 503 `NO_PROVIDERS`.
- Register 3 providers with presets morning/evening/night. Patch integrity with fallbacks that don't hit the network. Upload → 201 with 3 holders and the `FileInfo` shape.
- Bad sha256 → 400 `BAD_HASH`. Bad magic → 400 `BAD_CONTAINER`. Duplicate `file_id` → 409.
- `GET /api/clock` advances at the configured speed. `POST /api/clock {"advance_sim_minutes":120}` works in demo mode.
- `GET /api/network` keys match CONTRACT §8.
- SSE: connecting yields replayed events, each with an `id:` line. You may test the generator function directly.
- `GET /api/location-changes`: without `since` → empty lists + `last_id`; after emitting a `repair.done` for user 1's file → user 1 sees it with the current `FileInfo`, user 2 doesn't; calling again with the returned `last_id` → no changes.

## Definition of done
CONTRACT §17, plus:
- `python -m coordinator` starts with **no other module present** and serves `/api/clock`.
- With the modules present, it uses them automatically.

## Status (built 2 Dec 2026)

**Works:**
- Every CONTRACT §8 route, share links included (#13, 14 Dec): users, files (upload, list, details, download, verify, delete, receipt, receipt key), providers (register, heartbeat, schedule, exit, list), clock, presets, network, events, ledger, AI, demo controls.
- `GET /api/location-changes` and the SSE `id:` line (`CONTRACT-CHANGES.md` #2); `url` + `device_type` on every holder (#1); `GET /api/status` and SSE resume from `Last-Event-ID` (#3).
- Upload streams to `data/staging/<id>.bz1.part` while hashing, then: sha256 check → BZ1 structure check → Merkle root → placement → `files` + `pending` replicas → `deliver_now` → receipt. Partial files are always cleaned up.
- SQLite schema copied verbatim from CONTRACT §7; a pooled connection per call, never shared between callers (WAL, `busy_timeout=5000`, foreign keys).
- `SimClock` (thread-safe, fixed +05:30), `load_config()` (defaults → `config.json` → `BZ_CONFIG`; demo off forces speed 1; tolerates a BOM).
- Event bus: stores every event, pushes to SSE subscribers from any thread, never raises; replays the last 50 on connect; `: ping` every 15 s.
- Background loops (restarted if they crash): clock tick (`ledger.on_sim_hour` once per crossed sim hour, max 48, emits `clock.tick`), status watcher (`provider.status` on change), plus `integrity.run_background` / `ai_availability.run_background` when those modules exist.
- **Fallbacks:** a folder holding only a README counts as missing. The coordinator then uses `coordinator/fallbacks.py`, and `GET /api/status` shows which one is in use.
  - placement: every host counts as scheduled 24 h; the first 3 eligible hosts are chosen; a structural schedule check
  - integrity: synchronous PUT to the holders (stored on 2xx, staging deleted once all are stored), GET from an online stored holder with a sha256 check, `verify` → `pending`, unsigned receipt, `receipt-key` → 501
  - ledger: zero money
  - Merkle: a local copy of §12 that passes the contract test vectors
- Static mounts: `webcrypto/` (folder exists), `dashboard/` and `webapp/` (only once they have an `index.html`). CORS allows all origins.

**Not done / known issues:**
- `coordinator/admin.py` (14 Dec): operator commands on the coordinator's machine: `show`, and `reinstate <host> --why ...` for a suspension the network caused (relay timeouts); refused when the host has bad proofs.
- Share links are built (CONTRACT-CHANGES #13): `routes_files.py` share routes, table `shares` (token hashes only), the share page `share_page.html` served at `/` when `webapp/` has no `index.html`, and `?t=` hidden in the access log.
- Without module 02, every host counts as scheduled 24 h; without 03 there are no audits, repairs or receipt signatures. Modules 02, 03 and 07 now exist (3 Dec), so the coordinator loads them automatically. `GET /api/status` shows all four as `true`.
- **Integration notes (3 Dec, module 10):** `provider_status` gives a host `grace_s` to check in when its shift starts, and `online_now` drops a scheduled-off host quickly (CONTRACT-CHANGES #4).
- Graceful exit with the integrity fallback doesn't re-home copies (it logs a warning).
- The Merkle root is computed by reading the whole staged file into memory (fine up to the 100 MB limit).
- **Access log (10 Dec):** `HideAccountNames` in `__main__.py` writes `GET /api/users/salt?name=<hidden>`, because AROM's account name is the user's email. Test: `TestAccessLog`.
- **Rate limits** exist on the email endpoints (#7) and on login and sign-up (#10). There's still **no session expiry** (see `LAN-MVP-AUDIT.md`).
- **Internet hardening (13 Dec, CONTRACT-CHANGES #10):**
  - **I1:** `GET /api/clock` adds `demo_mode`, so hosts can refuse tamper, bitrot and wipe outside demo mode.
  - **I2:** `auth_limits.py` (in memory, keyed hashes, a new key on every restart). `routes_users.login` checks it before the password and counts each failure; `register` counts each sign-up. Config block `auth_limits`; `0` turns a limit off. The client address is `request.client.host`: run the coordinator directly on the internet (as `ORACLE-SETUP.md` does), not behind a proxy, or every request shares the proxy's address.
  - **I3:** `routes_providers.require_network_key`: with env `BZ_NETWORK_KEY` set, register needs `X-Network-Key` (403 `BAD_NETWORK_KEY`, checked first). `create_app` logs whether a key is set, and warns in real mode without one.
  - **Tests:** `TestDemoMode.test_clock_tells_hosts_the_mode`, `TestAuthLimits`, `TestNetworkKey`.
- **A host's new address (12 Dec, CONTRACT-CHANGES #9):**
  - `routes_providers.host_url` is the one url rule for register and heartbeat: `http(s)://host:port` only.
  - A heartbeat with a different `url` moves the host, logs "host X moved to Y", and emits `provider.moved`.
  - `routes_files.location_changes` passes `provider.moved` on to owners of files on that host, with their files' new holder addresses.
  - Integrity reads the host row fresh for every copy, check and download, so the new address is used at once.
  - Tests: `TestHostAddress`, plus `tests/address_test.py`.
- **Privacy (12 Dec, CONTRACT-CHANGES #8):**
  - `GET /api/users/salt` gives a stable stand-in salt (`fake_salt` in `routes_users.py`) for names with no account.
  - Login answers the same 401 for an unknown name and a wrong password.
  - `shared/privacy.mask_name` masks account names in `/api/network`, `/api/ledger/summary` and the hourly ledger events.
  - `db.init_db` masks names in older stored events once.
  - Tests: `TestPrivacy`.
- **Email verification (12 Dec, CONTRACT-CHANGES #7):**
  - **Code:** `email_verify.py` (rules, limits, sending) and `routes_email.py` (3 routes). There's one hook in `routes_users.register` and one in the upload route.
  - **Sending:** `smtplib` with STARTTLS or TLS and checked certificates. It runs in a worker thread, so a slow mail server doesn't stall other requests.
  - **Secrets:** the SMTP login comes only from env `BZ_SMTP_USER` / `BZ_SMTP_PASSWORD`. Errors log only the exception's class, never the address, code or login.
  - **Turning it on:** see `EMAIL-SETUP.md` in ROOT.
  - **Tests:** `TestEmailVerification`, `TestEmailTls`, `TestEmailOff` and `TestEmailHelpers` here, plus `tests/email_test.py` (a real coordinator process). Both use the local test mail server `tests/smtp_sink.py`; no real email is ever sent.
- `TestClient` prints a Starlette deprecation warning about `httpx`; harmless.

**How to run:** `python -m coordinator --port 8000` from ROOT. It prints the localhost and LAN URLs. Options: `--host`, `--config <json>`, `--ssl-certfile`/`--ssl-keyfile`. Interactive API docs: `http://localhost:8000/api/docs`.

**How to test:** `python -m unittest discover -s coordinator -p "test_*.py"` (56 tests, ~40 s; no network apart from a test mail server on 127.0.0.1). Quick check against a running server: `Invoke-RestMethod http://localhost:8000/api/status`.
