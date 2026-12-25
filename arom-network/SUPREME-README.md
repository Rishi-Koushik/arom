# Backslash Zero (\0): SUPREME README for making changes

> **You are a Claude model asked to change something in this project.** This one file explains the project, the rules, where everything lives, and step-by-step recipes for common changes. Read it top to bottom once before you touch anything. For exact details it points you to `CONTRACT.md` (the law) and each folder's `README.md`.

---

## 0. The 10 rules (read these even if you read nothing else)

1. **Where you work.**
   - Only inside `D:\Claude\project1`, called **ROOT**.
   - Run every command from ROOT.
   - Windows, PowerShell, Python 3.12.
2. **`CONTRACT.md` is the law.**
   - Never change API paths, JSON field names, database columns, status names, encryption or Merkle rules on your own. Those are **RED zone** (§4).
   - `CONTRACT-CHANGES.md` (if it exists) lists agreed exceptions, and it overrides the contract text.
3. **Edit only the files the task names.** If you need more, stop and say which ones and why.
4. **Keep diffs small.**
   - No renames, no refactors, no reformatting of code you weren't asked to touch.
   - Match the style of the surrounding code.
5. **No new dependencies.**
   - Python packages are limited to `fastapi`, `uvicorn`, `httpx`, `cryptography`.
   - `provider/`, `placement/` and `shared/` use the **standard library only**, because they also run on phones.
   - Web pages use **no CDNs, web fonts or online libraries**, because the venue may have no internet.
6. **Never weaken privacy.** The server must never see passwords, keys, file contents or real file names.
7. **Never break the core idea:**
   - every file is **3 encrypted copies on 3 devices whose declared usage hours together cover 24 hours**
   - a device that is off during its declared off-hours is **never penalised**
   - device A **always keeps a local record of where each file is stored**: which host device holds each copy, plus its address (§9, invariant 11)
8. **After any change:**
   - run the tests in §10
   - search the whole project for every number or name you changed, so all docs stay consistent
9. **Log contract changes.** If you added something to the contract (allowed only when it's additive; see §4), append an entry to `CONTRACT-CHANGES.md`.
10. **When unsure, stop and ask.** Report honestly what you did and what you did **not** verify (§11).

---

## 1. The project in 60 seconds

- **Team and project:** Backslash Zero (\0).
- **Event:** Hack With Hyderabad 4.0 (Devnovate × Hack With India). Microsoft Office Hyderabad, **18 Dec 2026**, **8 hours**, tagged **AI**, teams of 2–6.
- **What it does:** people store files on each other's spare disk space. It started LAN-only; since CONTRACT-CHANGES #11 the network runs on an Oracle Cloud server (ORACLE-SETUP.md) and hosts on **any Wi-Fi or mobile data** connect out to it (relay hosts), so nobody needs to share a network. A cloud host stores and serves only when no other host can (#12, standby).
- **Apps (Dec 2026):** **Clear Sky** (store files; laptop + Android, `D:\Claude\clear-sky`) and **Echidna's Source** (host; laptop + Android, `D:\Claude\echidnas-source`). No billing in either for now.
- **Roles:** **A** = user (browser) · **B** = host / provider device · **C** = coordinator server.

```
A (browser): gzip → AES-256-GCM, key never leaves the browser  ── PUT ──▶  C (coordinator)
C: checks the container, computes the Merkle root, picks 3 hosts whose
   usage hours together cover 24 h                                ── PUT ──▶  B, B, B (hosts)
C, every few seconds: Merkle spot-checks, but only on hosts that should be on now
   → re-creates lost or corrupted copies on another host whose hours fill the gap
A keeps a location record: for each file, which 3 hosts hold it and their addresses
   (updated after every upload, file list and repair; if A was offline, it asks C
    "what changed since my last check?" when it's back)
A downloads: C fetches from any online holder (sha256-checked) → the browser decrypts
Ledger: users billed per GB-month, hosts earn per verified GB-hour (demo credits, in paise)
```

- **Prototype scope:** LAN first, now also the internet through the Oracle server (relay hosts, #11). Read `SCOPE.md` for the full "can / cannot" list. Never claim a "cannot" item works.
- **Demo clock:** speed 360, so 1 simulated hour = 10 real seconds and a day ≈ 4 minutes. Hosts switch on and off by their schedule as the simulated day passes.
- **Hosts' usage hours** are asked when the host account is created (a preset, custom hours, or plain words via AI).

---

## 2. Is the code there yet? (check before you start)

As of 3 Dec 2026 the backend exists and is tested: 01, 02, 03, 04, 05, 07, 09 and 10. The web app (06), dashboard (08), AI (11) and pitch (12) are not built yet. A command-line user app stands in for the web app: `tests/bzcli.py`.

**Update (10 Dec 2026):** the user-facing apps are now the two desktop/phone apps **AROM** and **AROM Host**, built outside ROOT in `D:\Claude\bz-app` and `D:\Claude\bz-host`. They talk to this backend. `webapp/` and `dashboard/` still hold only their plans. Everything added after 3 Dec is listed in **§15**.

Before changing anything:

1. **List the folder** you'll touch.
   - **Only a `README.md` inside?** The module isn't built yet. Your change goes into that README (the plan), **not** into new code.
   - **Never build a whole module unless the task says so.**
2. **Read that folder's README → "Status" section:** what works, how to run it, how to test it.
3. **Check `CONTRACT-CHANGES.md`** (if present) for agreed deviations.

---

## 3. Where everything lives

| Path | Module | What's inside | Notes |
|---|---|---|---|
| `README.md` | – | Team plan, which model builds what, the 8-hour plan | |
| `CONTRACT.md` | – | **The law:** APIs, DB, crypto, test vectors | Mostly RED |
| `CONTRACT-CHANGES.md` | – | Agreed deviations (append only) | May not exist yet |
| `SCOPE.md` | – | Prototype can / cannot | |
| `SUPREME-README.md` | – | This file | |
| `comparison.html` | – | Benchmark page, Backslash Zero pinned on top | Data in `const DATA = [...]` (§7, R12) |
| `docs/background/` | – | Old design notes | History only. **Don't edit.** |
| `requirements.txt`, `config.json` | 01 | Dependencies; default settings | |
| `coordinator/` | 01 | FastAPI app: routes, DB schema, SSE events, clock loop, fallbacks | |
| `shared/config.py`, `shared/clock.py` | 01 | Config loader; simulated clock | stdlib |
| `placement/`, `shared/presets.json` | 02 | Schedules, coverage, choosing the 3 holders | stdlib only |
| `integrity/`, `shared/merkle.py` | 03 | Audits, liveness, delivery, repair, receipts; Merkle proofs | `merkle.py` is RED |
| `provider/` | 04 | Host agent | stdlib only; runs on phones |
| `webcrypto/` | 05 | Browser crypto (`bzcrypto.js`), Python reference, test page | **RED** |
| `webapp/` | 06 | User web app served at `/` | offline: no CDN |
| `ledger/` | 07 | Billing and host earnings | |
| `dashboard/` | 08 | Live dashboard at `/dashboard/` | offline: no CDN |
| `launcher/`, `run.py` | 09 | Starts everything; LAN/HTTPS; reset | |
| `tests/` | 10 | End-to-end tests, chaos drills, smoke test, `DEMO.md` | |
| `ai_availability/` | 11 | Usage hours in plain words; learned availability | optional module |
| `pitch/` | 12 | Pitch script, slides, judge Q&A, submission text | |
| `data/` | runtime | Database, staging, host storage, logs, keys | **Never edit by hand.** Wipe only with `python run.py --reset` |
| `MOBILE-BUILD.md`, `MOBILE-BACKEND.md` | – | Plan for AROM on Android, and the backend changes phone hosts need (6 Dec) | Plans with open decisions (§15.7) |
| `HANDOFF-LAPTOP.md`, `LAPTOP-CHANGES.md` | – | Phone design work (themes, textures, motion) and how to bring it to the laptop app (6 Dec) | Front-end only |
| `LAPTOP2-SSH-HANDOFF.md` | – | Setting up a second laptop as a host over SSH | |
| `LAN-MVP-AUDIT.md` | – | LAN MVP audit (10 Dec): gap matrix, fixes made, test report, decisions D1–D7 (D1 email verification built 12 Dec) | Read before working on the MVP spec |
| `EMAIL-SETUP.md` | – | How the network's owner turns on email verification: `config.json` block, SMTP login from env, test mail server, offline limits (12 Dec) | Never put the SMTP password in a file |
| `share/` | – | Files served to other laptops: `AROM.exe`, `AROM-Host.exe`, `bz-host-kit.zip`, `bz-sender-kit.zip`, laptop-2 handoffs | Rebuilt by hand; may be stale |
| `received/` | test output | Files downloaded back in the sender test (every file type, including programs and scripts) | Test data. **Never run anything in it.** |
| `D:\Claude\bz-app` (outside ROOT) | 06 (replacement) | **AROM**, the requester app (Tauri 2: Windows + Android) | Rules in `bz-app\FRONTEND-HANDOFF.md` |
| `D:\Claude\bz-host` (outside ROOT) | 08 (host side) | **AROM Host**, the host app (Tauri 2: Windows) | Links to the `provider/` agent |
| `D:\Claude\AROM-Frontend` (outside ROOT) | – | Copy of AROM's `src\` plus `UI-DETAILS.md` (every screen) | Refresh with its `sync.ps1`; never edit the copy |
| `D:\Claude\AROM` (outside ROOT) | – | The installed laptop apps `AROM.exe` and `AROM Host.exe` | Replaced by hand after each build (§15.6) |

---

## 4. Change zones: what you may change

### 🟢 GREEN: any model, low risk
- Wording, labels, colours and layout (CSS) in `webapp/`, `dashboard/`, `comparison.html`, `pitch/`
- Typos and clarity in docs, **without changing facts or numbers**
- Adding new tests
- Log messages and comments

### 🟡 YELLOW: allowed, but update docs and tests **in the same change**
- `config.json` values: prices, payouts, timings, clock speed, demo scale, ports
- Schedule presets (`shared/presets.json`, plus the CONTRACT §6 table)
- The launcher's demo hosts
- **Additive** API changes: a new *optional* response field, a new endpoint, a new event type (log them in `CONTRACT-CHANGES.md`)
- New phrases for the AI hours parser
- Bug fixes **inside one module** that keep its functions and endpoints the same
- Scores or rows in `comparison.html` (say why in your report)

### 🔴 RED: do NOT change it yourself
Write the proposal in `CONTRACT-CHANGES.md` and tell the human to use **Opus 5.5**:
- The BZ1 file container, key derivation (PBKDF2/HKDF), AES-GCM usage, file-name encryption
- Merkle rules or any test vector; receipt format or signing
- Renaming or removing API paths, JSON fields or status names
- Database schema owned by module 01. (You *may* add new tables prefixed with your module's name, e.g. `ai_…` or `ledger_…`.)
- The number of copies (`replicas`), the 24-hour coverage rule, or the "scheduled off-time is never penalised" rule. These are the **team's own design decisions**, so ask the human first.
- Login, tokens, or anything that could expose keys or plaintext
- Refactors across modules

---

## 5. Which model should do which change

| Change | Model | Effort |
|---|---|---|
| 🟢 Green | Haiku 5.5 (or Sonnet 5.5) | low |
| 🟡 Yellow, inside one module | Sonnet 5.5 | medium |
| 🟡 Yellow, touching 2+ modules or the API | Sonnet 5.5 | high |
| 🔴 Red | Opus 5.5 | high |
| "It broke and nobody knows why" | Opus 5.5 | high |

---

## 6. How to do a modification (step by step)

1. **Read** §0 and skim this whole file once.
2. **Classify** the task's zone (§4). Red → stop and report.
3. **Read** the `README.md` of every folder you'll touch, plus the related `CONTRACT.md` section (§8 tells you which).
4. **Check** whether the code exists (§2).
5. **Find every place affected.** Use your search tool across ROOT for each name or number you'll change (e.g. `warn_below`, `₹0.30`, `Lab-PC-A`, `"morning"`).
6. **Make the smallest change** that does the job.
7. **Update every doc that states the changed fact:** CONTRACT §3 defaults, `SCOPE.md`, module READMEs, `tests/DEMO.md`, `pitch/`, `comparison.html`.
8. **Run the tests** (§10).
   - If one fails, fix your change or revert it.
   - **Never delete or weaken a test to make it pass.** If the task deliberately changes behaviour, update that test's expected value and say so in your report.
9. **Report** using the template in §11.

---

## 7. Recipes for common changes

### R1. Change prices or host payout (🟡)
- **Edit:** `config.json` → `pricing.tiers`, `pricing.payout_paise_per_gb_month`, `pricing.platform_overhead_paise_per_gb_month`.
- **Margin check:** cost per user-GB-month = `replicas × payout + overhead`. With the defaults that's 3 × 5 + 2 = **17 paise**. Every tier's price should be ≥ the cost; if one isn't, say so in your report.
- **Also update:**
  - CONTRACT.md §3 (default JSON) and §15 (the cost line)
  - `ledger/README.md` test numbers and `ledger/test_ledger.py` expected values
  - any prices quoted in `pitch/` and `comparison.html`
- **Reference values with the defaults:**
  - 1,200 GB → 3,000 + 22,500 + 4,000 = **29,500 paise (₹295)**
  - 2,000 GB → 45,500 paise
- **Verify:** the ledger tests, plus `GET /api/ledger/quote?gb=1200`.

### R2. Change the demo clock speed or start time (🟡, often no code at all)
- **For one run:** `python run.py --speed 60`.
- **Permanently:** `config.json` → `clock.speed`, `clock.start_time` ("HH:MM", IST).
- **What speed means:** simulated seconds per real second.

  | speed | One simulated day lasts |
  |---|---|
  | 360 (default) | ≈ 4 minutes |
  | 3600 (tests) | ≈ 24 seconds |
  | 60 | 24 minutes |
- **If you change the default:** update `SCOPE.md` ("1 day ≈ 4 minutes"), `tests/DEMO.md` timings, and the dashboard speed buttons if they no longer make sense.

### R3. Change detection or repair timings (🟡)
- **Edit:** `config.json` →
  - `liveness.grace_s` (seconds without a heartbeat before a host counts as unexpectedly offline; default 12)
  - `liveness.lost_after_sim_h` (simulated hours before its copies are declared lost; default 12, which is ≈ 2 real minutes at speed 360)
  - `audit.interval_s`
  - `repair.interval_s`
- **Also update:** the numbers in `SCOPE.md` ("~12 s", "12 simulated hours ≈ 2 minutes") and `tests/DEMO.md`.

### R4. Add or edit a schedule preset (🟡)
- **Edit:** `shared/presets.json`. Each entry is `"key": {"label": "...", "windows": [...]}`. Also update the CONTRACT §6 preset table.
- **Window rules:**
  - `days` is drawn from `mon…sun`, or exactly `["*"]`
  - times are `"HH:MM"` on 15-minute steps
  - `"24:00"` is allowed as an end
  - **end ≤ start means the window runs overnight**
- **Built-in copies:** the web app, dashboard and provider read presets from `GET /api/presets`. The coordinator or provider may also hold a built-in fallback copy, so search for the preset key and update every copy.
- **Verify:** the placement tests, then `GET /api/presets`.

### R5. Change the demo hosts (🟡)
- **Edit:** the launcher profiles in `launcher/` (the table lives in `launcher/README.md`).
- **Current hosts:**

  | Host | Port | Hours |
  |---|---|---|
  | Lab-PC-A | 9001 | morning 06–14 |
  | Hostel-Laptop-B | 9002 | evening 14–22 |
  | Library-Desktop-C | 9003 | night 22–06 |
  | Faculty-PC-D | 9004 | office Mon–Fri 09–18 |
  | Student-Laptop-E | 9005 | student 17–01 |
  | Old-Phone-F | 9006 | night 22–06 (on its charger) |
- **Keep:**
  - three shift hosts (morning, evening, night) that together cover 24 h
  - **no always-on host** by default. It would grab a copy of every file and hide the "different hours" idea.
- **Also update:** the `launcher/README.md` table, the `placement/README.md` tests that mention the launcher hosts, drill b in `tests/README.md` (the night spare), and `tests/DEMO.md`.

### R6. Change UI text or styling (🟢)
- **Files:** `webapp/` (`index.html`, `app.js`, `style.css`) or `dashboard/` (`index.html`, `dashboard.js`, `style.css`).
- **Rules:**
  - no CDN, fonts or libraries
  - colour is never the only signal (add an icon or text)
  - text contrast ≥ 4.5:1
  - the dashboard must stay readable on a projector (1920×1080 and 1366×768)
- **Don't touch the API calls** unless the task says so.
- **Verify:**
  - open `http://localhost:8000/` or `/dashboard/`; add `?mock=1` if the coordinator isn't running
  - check the browser console shows no errors
  - hard-reload (Ctrl+F5) to beat the cache

### R7. Add an optional field to an API response (🟡, additive)
- **Edit** the module that builds the response (usually `coordinator/views.py` or the module function it calls).
- **Record it:** add the field to the shape in CONTRACT §8, and log it in `CONTRACT-CHANGES.md` as "additive".
- **Never rename or remove an existing field.** Consumers ignore fields they don't know, so only update `webapp/` or `dashboard/` if the task asks you to *display* the new one.

### R8. Add a new coordinator endpoint (🟡)
- **Edit** the routes in `coordinator/`. Follow the error format and auth headers in §8.10.
- **Record it** in CONTRACT §8 and `CONTRACT-CHANGES.md`.
- **Test it** with a FastAPI `TestClient` test in `coordinator/`.

### R9. Add a new event type (🟡)
- **Emit** it from the producing module with `ctx.emit("<area>.<thing>", {...})`.
- **Record it** in the CONTRACT §10 table and `CONTRACT-CHANGES.md`.
- **Optional:** show it in the dashboard feed as one short human sentence with an icon.

### R10. Fix a bug (🟡 if it's inside one module)
- **Reproduce it first.** Write a failing unit test when you can.
- **Fix it in one module,** then run that module's tests plus the smoke test.
- **Report** the root cause in one or two sentences.
- **Red-zone code** (crypto, Merkle, receipts, schema): don't fix it. Describe the bug and escalate to Opus.

### R11. Teach the AI hours parser a new phrase (🟡)
- **Edit:** the rules table in `ai_availability/`, and add the phrase to `ai_availability/test_ai.py`.
- **The result must pass `placement.validate_schedule`.**
- **Keep the LLM path optional,** with the rules parser as the fallback.

### R12. Update the comparison page `comparison.html` (🟡 for data, 🟢 for text)
- **Where the data lives:** `const DATA = [...]` inside the `<script>`. It's one long line of JSON, so search for `"name":"<project>"` to find a row.
- **Row fields:**

  | Field | Meaning |
  |---|---|
  | `name`, `event`, `what` | Project name, event · prize, one-line description |
  | `type` | One of `Storage`, `Big hackathon`, `Global comp.`, `India`, `Web3 infra`, `Yours (draft)`, `Yours` |
  | `pr` | General problem relevance |
  | `ai` | How central AI is to the project |
  | `loc` | India fit |
  | `te`, `inn`, `fi`, `ps` | Technical execution, innovation, feasibility/impact, presentation |
  | `ours` | `true` **only** for Backslash Zero |
  | `top` | `true` for overall winners, world champions and global top-3s |
- **Formulas:**
  - Hack With Hyd relevance = `0.5*pr + 0.25*ai + 0.25*loc` (function `relOf`).
  - Average = mean of relevance, `te`, `inn`, `fi`, `ps`.
  - Ranks, summary cards and "what changed" are computed automatically.
- **Your scores:** edit the row with `"ours":true`. Keep **exactly one** such row.
- **Static text:** the "What already exists" and "Relevance" sections are plain HTML. Keep every claim sourced.
- **Verify:** reload the page (add `?v=2` to beat the cache). The browser console must show no errors, invalid JSON blanks the whole table, and the pinned row must still stay at the top when you scroll.

### R13. Edit the pitch, slides or Q&A (🟢)
- **Files:** `pitch/` only.
- **Rules:**
  - Never claim anything from `SCOPE.md`'s "cannot" list.
  - Mark external prices "as of <date>".
  - Use plain language.

### R14. Change ports (🟡)
- **Edit:** `config.json` → `coordinator.port`, the provider's `--port`, and the launcher constants.
- **Also update:** `README.md` §4, `launcher/README.md`, and CONTRACT §2 if a default changes.

### R15. Change the number of copies or the coverage rule (🔴)
`config.json` does have `replicas`, but changing it changes cost (R1), the demo, the pitch, `SCOPE.md` and the core idea. **Ask the human first.**

---

## 8. Quick reference

### 8.1 Commands (PowerShell, from ROOT)
```powershell
cd D:\Claude\project1
pip install -r requirements.txt                       # once
python run.py                                         # coordinator + 6 demo hosts; opens the web app + dashboard
python run.py --providers 3 --speed 3600 --no-browser # fast, headless
python run.py --lan                                   # coordinator only; prints the command for teammates' laptops
python run.py --lan --real                            # the same in real mode: real IST clock, demo buttons refused
python run.py --https                                 # self-signed HTTPS so other laptops' browsers can encrypt
python run.py --reset --yes                           # wipe ROOT\data only
python run.py --dry-run                               # print the commands only
python -m coordinator --port 8000                     # coordinator alone
python -m provider --coordinator http://<C-ip>:8000 --port 9001 --data-dir data/providers/p1
python -m unittest discover -s <folder> -p "test_*.py"
python tests\bzcli.py --server http://127.0.0.1:8000 signup <name>   # command-line user app (no front end needed)
```
Two-laptop test: `tests/LAN-TEST.md`.

| Page | URL |
|---|---|
| Web app | `http://localhost:8000/` |
| Dashboard | `http://localhost:8000/dashboard/` |
| Crypto self-test | `http://localhost:8000/webcrypto/test.html` |
| Clock (API) | `http://localhost:8000/api/clock` |

### 8.2 Config keys (`config.json`; defaults in CONTRACT §3)

| Key | Default | Meaning |
|---|---|---|
| `coordinator.host` / `.port` | `0.0.0.0` / `8000` | Where the coordinator listens |
| `data_dir` | `data` | Runtime folder |
| `demo_mode` | `true` | Enables the demo clock, demo buttons and demo money scale |
| `clock.speed` / `.start_time` | `360` / `"08:00"` | Simulated seconds per real second; start time (IST) |
| `replicas` | `3` | Copies per file (🔴) |
| `leaf_size` | `1024` | Merkle leaf bytes (🔴) |
| `max_file_mb` | `100` | Upload limit |
| `audit.interval_s` / `.batch` / `.leaves_per_audit` / `.deadline_s` | `5` / `3` / `4` / `2.0` | Spot-check cadence and strictness |
| `liveness.heartbeat_interval_s` / `.grace_s` | `3` / `12` | Heartbeats; unexpected-offline threshold (real seconds) |
| `liveness.boundary_grace_sim_min` | `15` | No penalties near the edge of a schedule window |
| `liveness.lost_after_sim_h` | `12` | Simulated hours before an unexpectedly-offline host's copies are lost |
| `repair.interval_s` | `3` | Repair loop cadence |
| `vetting.audits_to_pass` / `.max_vetting_holders_per_file` | `10` / `1` | New-host trust |
| `reputation.start` / `.alpha` / `.suspend_below` / `.suspend_after_bad_proofs` | `0.5` / `0.1` / `0.2` / `2` | Reputation maths |
| `coverage.warn_below` | `0.95` | Warn when the 3 hosts' hours cover less than this |
| `pricing.tiers` | 30 / 25 / 20 / 18 paise per GB-month, for bands up to 100 / 1,000 / 10,000 GB / above | User price (cumulative bands) |
| `pricing.payout_paise_per_gb_month` / `.platform_overhead_paise_per_gb_month` | `5` / `2` | Host pay; our overhead |
| `pricing.hold_pct_while_vetting` | `50` | % of a new host's pay held back |
| `pricing.demo_billing_scale` | `1000` | Demo: 1 MB billed as 1 GB (always labelled on screen) |
| `compare.google_one_monthly_paise` | 100 GB = 13,000; 2,000 GB = 65,000 | For quotes (verify before the pitch) |
| `compare.b2_usd_per_tb_month` / `.inr_per_usd` | `6.95` / `87` | Backblaze B2 comparison |
| `ai.enabled` / `.llm_url` / `.llm_model` / `.llm_api_key_env` / `.min_observations_per_slot` | `true` / `""` / `""` / `BZ_LLM_API_KEY` / `3` | Optional AI module |
| `auth_limits.login_fails_per_name` / `.login_fails_per_source` / `.login_window_min` / `.signups_per_source_per_hour` | `10` / `10` / `15` / `10` | Wrong-password and sign-up limits (CONTRACT-CHANGES #10); `0` = off |
| env `BZ_NETWORK_KEY` (not a config key) | unset | When set on the coordinator, adding a host needs it; a host agent sends its own env value (#10) |

### 8.3 Coordinator API (exact shapes in CONTRACT §8)
`(U)` needs a user token · `(P)` needs a provider token · `(demo)` works in demo mode only.

| Area | Endpoints |
|---|---|
| Users | `GET /api/users/salt?name=` · `POST /api/users/register` · `POST /api/users/login` |
| Files | `PUT /api/files/{file_id}` (U) · `GET /api/files` (U) · `GET /api/files/{id}` (U) · `GET /api/files/{id}/blob` (U) · `POST /api/files/{id}/verify` (U) · `DELETE /api/files/{id}` (U) · `GET /api/files/{id}/receipt` (U) · `GET /api/receipt-key` · `GET /api/location-changes?since=` (U) |
| Providers | `POST /api/providers/register` · `POST /api/providers/{id}/heartbeat` (P) · `PUT /api/providers/{id}/schedule` (P) · `POST /api/providers/{id}/exit` (P) · `GET /api/providers` |
| System | `GET /api/clock` · `POST /api/clock` (demo) · `GET /api/presets` · `GET /api/network` · `GET /api/events` (Server-Sent Events) · `GET /api/status` (which modules are loaded) |
| Ledger | `GET /api/ledger/summary` · `GET /api/ledger/quote?gb=` |
| AI | `POST /api/ai/parse-schedule` · `GET /api/ai/predictions` (501 if the module is missing) |
| Demo | `POST /api/demo/providers/{id}/{offline\|online\|tamper\|bitrot\|wipe}` (demo) |
| Share (#13) | `POST`/`DELETE /api/files/{id}/share` (U) · `GET /api/share/{file_id}?t=` · `GET /api/share/{file_id}/blob?t=` |

### 8.4 Provider API (CONTRACT §9; every endpoint except `/` and `/health` needs `X-Provider-Token`)
`GET /` (status page) · `GET /health` · `PUT`/`GET`/`DELETE /replicas/{file_id}` · `POST /audit` · `POST /demo/{offline|online|tamper|bitrot|wipe}`

While the host is "off" (outside its hours, or forced off), data endpoints return **503 `OFFLINE`** and it sends no heartbeats.

`tamper`, `bitrot` and `wipe` work only while the coordinator's `GET /api/clock` says `demo_mode: true`; otherwise 409 `NOT_DEMO_MODE` (CONTRACT-CHANGES #10). `offline`/`online` work on every network.

### 8.5 Events (CONTRACT §10; each SSE message carries `id: <event id>`)
`clock.tick` · `provider.registered` · `provider.status` · `provider.state` · `file.uploaded` · `file.status` · `replica.stored` · `replica.pending` · `replica.failed` · `audit.result` · `repair.started` · `repair.done` · `placement.gap` · `ledger.entry` · `ai.insight`

### 8.6 Database (SQLite `data/coordinator.db`; CONTRACT §7)
- **Tables:** `users`, `sessions`, `providers`, `files`, `replicas`, `audits`, `ledger`, `events`, plus module tables prefixed `ai_` or `ledger_`.
- **Statuses** (names are 🔴):

| Thing | Values |
|---|---|
| Provider **state** (stored) | `vetting` · `active` · `suspended` · `exited` |
| Provider **status** (derived) | `online` · `offline_expected` · `offline_unexpected` · `suspended` · `exited` |
| **Replica** | `pending` · `stored` · `suspect` · `corrupt` · `lost` · `to_remove` · `removed` |
| **File** (derived) | `staging` · `stored` · `degraded` · `lost` |

### 8.7 Schedules and presets (CONTRACT §6)
- **Format:** `{"label": "...", "windows": [{"days": ["mon","tue"], "start": "09:00", "end": "18:00"}]}`. The times are IST (fixed +05:30).
- **Slots:** 15-minute slots, 672 per week; slot 0 = Monday 00:00.
- **Coverage:** `c1` = share of slots with ≥1 holder on (goal 1.0) · `c2` = ≥2 on · `expected` = probability-weighted (uses AI predictions when available).
- **Presets:**

| Key | Hours |
|---|---|
| `always` | 24 h |
| `morning` | 06–14 |
| `evening` | 14–22 |
| `night` | 22–06 |
| `office` | Mon–Fri 09–18 |
| `student` | 17–01 |
| `lab` | Mon–Sat 08–17 |

### 8.8 Crypto, Merkle and receipts (🔴 read-only facts; full spec in CONTRACT §12–§14)
- **Keys:**
  - master = PBKDF2-HMAC-SHA256, 600,000 iterations, 16-byte salt
  - HKDF info strings `bz/auth/v1` and `bz/enc/v1`
  - the per-file key uses `bz/file/v1` with salt = the file id
- **BZ1 container:**
  - 32-byte header, magic `BZ1\0`
  - 1 MiB chunks, each AES-256-GCM with its own random 12-byte nonce
  - AAD = header ‖ chunk index
  - the file name is encrypted with AAD `bz/name/v1`
- **Merkle:** 1024-byte leaves; `SHA256(0x00‖leaf)`; `SHA256(0x01‖left‖right)`; an odd node is **promoted, not duplicated**.
- **Receipts:**
  - ECDSA P-256 / SHA-256, raw r‖s, base64
  - the server sends the exact signed string as `receipt_canonical`
  - receipts contain **no floats** (`coverage_bp` is an integer)
- **Secure context:** browsers allow Web Crypto only on **https or localhost**.

### 8.9 Conventions (CONTRACT §4)

| Thing | Rule |
|---|---|
| IDs | 32 lowercase hex characters |
| Simulated time | ISO 8601 with `+05:30` |
| Real time | ISO 8601 UTC (`Z`) |
| Money | **paise** (₹1 = 100 paise) |
| Sizes | bytes (GB = 10⁹ bytes) |
| Errors | `{"error": {"code": "UPPER_SNAKE", "message": "..."}}` with a matching HTTP status |
| Auth headers | `Authorization: Bearer <token>` (users) · `X-Provider-Token: <token>` (hosts, both directions) |

---

## 9. Invariants (must still be true after your change)

1. **Privacy:** the server never sees passwords, keys, file contents or real file names.
2. **Copies:** each file aims for **3 copies on 3 different hosts whose hours cover 24 h**, and the system warns when that's impossible.
3. **Fairness:** a host that is off during its **declared** off-hours is **never** penalised. No reputation, pay or copy-status changes.
4. **No bad copies:** a corrupted copy is never served to a user (sha256 check on download).
5. **Staging:** the coordinator's temporary copy is deleted once 3 copies are stored.
6. **Portability:** `provider/`, `placement/` and `shared/` stay standard-library only; web pages work fully offline.
7. **Resilience:** the coordinator still starts if optional modules are missing (it uses fallbacks).
8. **Money:** it's demo credits in paise, and the demo scale is always labelled on screen.
9. **Test vectors:** CONTRACT §12–§13 must always pass.
10. **Safe reset:** `python run.py --reset` only ever deletes `ROOT\data`.
11. **Location record on A:** the user's device always keeps, for each of its files, which host devices hold the copies and their addresses (`localStorage["bz-locations"]`, filled from `FileInfo.holders[].name/device_type/url`).
    - Write it on every `FileInfo` the app receives (upload, file list, file details).
    - Refresh it on `repair.done`, `replica.stored` and `file.status` events, and on app start.
    - Remove it when the file is deleted.
    - On screen, show the device name and type, not the raw address.
    - Never drop `url` or `device_type` from `FileInfo.holders`. Full rule: `CONTRACT-CHANGES.md` #1.
    - **Changes while away:** copies move straight away, even if the user is offline; repairs **never wait** for the user. The device catches up with `GET /api/location-changes?since=<id>` at app start, after login, and **whenever the live connection comes back after a drop**. It saves the locations **first**, then its "last checked" marker (`bz-locations-since`), then shows one "While you were away" notice. The coordinator and hosts never contact the user's device: it always asks. Full rule: `CONTRACT-CHANGES.md` #2.

---

## 10. Testing and verification

| What | Command / action |
|---|---|
| One module | `python -m unittest discover -s <folder> -p "test_*.py"`. Folders: `coordinator`, `placement`, `integrity`, `provider`, `webcrypto`, `ledger`, `ai_availability`, `launcher` |
| Browser crypto | Open `http://localhost:8000/webcrypto/test.html` → everything PASS |
| Smoke test (whole system) | `python tests\smoke.py` (if module 10 has built it) |
| End-to-end | `python tests\e2e_test.py` |
| Failure drills | `python tests\chaos.py` |
| Safety (every file type, hosts hold only ciphertext, nothing runs) | `python tests\safety_test.py` (ports 8100, 9101–9106; ~1–2 min) |
| Coordinator down + forgotten password | `python tests\resilience_test.py` (direct reads with the read key; recovery kit) |
| HTTPS on the LAN | `python tests\https_test.py` |
| Real-time mode (`demo_mode: false`) | `python tests\realtime_test.py` |
| Email verification (CONTRACT-CHANGES #7) | `python tests\email_test.py` (ports 8460, 9461–9463 and a local test mail server; no real email; ~10 s) |
| A host's new address (CONTRACT-CHANGES #9) | `python tests\address_test.py` (ports 8480, 9481–9483, 9489; ~30 s) |
| Internet hardening (CONTRACT-CHANGES #10) | `python tests\internet_test.py` (ports 8490, 9491; ~15 s): a real-mode network with a key, a real host, login limits |
| The Oracle Cloud setup | `ORACLE-SETUP.md` §6 (checks to run against the cloud network) |
| Two real laptops | Sender: `python tests\sender_check.py --server http://<C-ip>:8000`. Host: `python tests\host_scan.py`, then `python tests\peek_as_host.py` (tries to read what it holds) |
| Quick API check | `Invoke-RestMethod http://localhost:8000/api/clock` and `Invoke-RestMethod http://localhost:8000/api/network \| ConvertTo-Json -Depth 5` |
| Web pages | Open them, check the console has no errors, hard-reload with Ctrl+F5 |
| Docs consistency | Search ROOT for the old value of anything you changed. There should be no leftovers. |
| Leftover processes | Ctrl+C in the `run.py` window, then `netstat -ano \| findstr :8000` should show nothing listening |

**If a test file doesn't exist yet** (the module isn't built): say so in your report. Don't invent results.

**Redirecting test output to a file?** Run `$env:PYTHONIOENCODING = "utf-8"` first. Otherwise Windows uses cp1252 and `chaos.py`, `safety_test.py` and `resilience_test.py` crash while printing `→`, `≥` or `✓`. That's a console problem, not a test failure.

**`tests\smoke.py` uses the live `data\` folder and port 8000.** Don't run it while a real network (laptop 2's host) depends on that data: it adds 6 demo hosts and runs a fast clock.

---

## 11. Report template (send this back when you finish)

```
## Change report
Task: <one line>
Zone: green | yellow | red (stopped)
Files changed: <path: what changed>   (one line each)
Docs updated: <paths, or "none needed">
Contract: unchanged | additive (logged in CONTRACT-CHANGES.md)
Tests run: <command → pass/fail counts>
Manual checks: <what you opened or looked at>
Not verified / risks: <honest list>
Needs a bigger model: <only if something is red zone or unclear>
```

---

## 12. Task template (for the human sending a task)

```
Read D:\Claude\project1\SUPREME-README.md first, then do this:
TASK: <what to change, in 1–2 sentences>
FILES YOU MAY EDIT: <paths>   (or: "your choice, but stay inside one module")
DONE WHEN: <what I should see>, and the relevant tests pass
DO NOT: <anything off limits>
Reply with the change report from §11.
```

---

## 13. Glossary

| Term | Meaning |
|---|---|
| A / B / C | User (browser) / host device / coordinator server |
| Host, provider | A device offering spare disk space |
| Holder | A host that keeps a copy of a particular file |
| Replica, copy | One encrypted copy of a file on one host |
| Usage hours, schedule | When a host's device is usually on. Asked at host sign-up. |
| Coverage `c1` / `c2` | Share of the week with ≥1 / ≥2 holders on |
| Gap | Hours when no holder of a file is on |
| Simulated clock, speed | Demo time running faster than real time (360× by default) |
| Slot | 15 minutes; a week has 672 of them |
| `offline_expected` | Off, but the schedule says off (or it's within 15 simulated minutes of a schedule edge). Never penalised. |
| `offline_unexpected` | Off while promising to be on. Counts against it. |
| Vetting | A new host's trial period (10 passed checks) |
| Reputation | 0–1 score from passed and failed checks |
| Held pay / release / forfeit | Part of a new host's pay kept back; paid out on graceful exit, lost on cheating |
| BZ1 | The encrypted file format the browser produces |
| Merkle root / proof / audit | A fingerprint of a file / evidence that a host still has a piece of it / a spot-check |
| Staging | The coordinator's temporary copy until 3 hosts have the file |
| Receipt | A signed statement of where a file is stored |
| Location record | Device A's own saved list of which hosts hold each of its files, with their addresses |
| Demo scale | Demo billing multiplier (1 MB billed as 1 GB) |
| Fallback | A stand-in the coordinator uses when an optional module is missing |

---

## 14. Known gotchas

| Gotcha | What to do |
|---|---|
| Web Crypto needs **https or localhost** | A teammate's laptop opening `http://<LAN-IP>:8000` can't encrypt. Use `localhost` on the coordinator laptop, or `python run.py --https`. |
| IST time zone | It's a **fixed +05:30 offset** on purpose: Windows has no tz database. **Don't** "fix" it with `zoneinfo`. |
| Running Python files | Run packages as `python -m <package>` from ROOT. Running a file directly breaks the imports. |
| SQLite connections | Take a connection per operation (`ctx.db()`), close it (that returns it to the pool), keep transactions short. WAL mode is on. In background loops, never query once per file: ask for all files in one query. |
| Browser cache | After editing a static page, hard-reload (Ctrl+F5) or add `?v=2` to the URL. |
| Port already in use | An old `run.py` is still running. Close it. |
| Big files | Uploads over 100 MB (`max_file_mb`) are rejected. |
| Breaking the morning or evening demo host | Shows a coverage gap. That's **expected**: there's no full spare for those hours. Breaking the **night** host is the clean demo, because Old-Phone-F replaces it with full coverage. |
| `comparison.html` data | One line of JSON. A missing comma blanks the whole table, so check the browser console after editing. |
| Docs that repeat numbers | Prices, timings and host names appear in several files. Always search before and after editing. |
| AROM apps and old saves | The apps keep their data per Windows user / phone (`localStorage`, `remember.bin`). After backend resets (`run.py --reset`), saved accounts point at users that no longer exist: sign out in the app, or clear its data. |
| `share/` exe files | They're copies made by hand. Rebuild and re-copy before handing them to another laptop (§15.6). |
| Laptop 2's host | Never run `--exit` for a real teammate's host to "clean up". Retire stale entries on the coordinator instead. |
| AROM Host shows another host's numbers or "Agent offline" | Account → Host agent must be the agent on this laptop (`http://127.0.0.1:<port>`). Wrong one: **Unlink this app**, enter it, **Link**. Turn off/on also needs Space → Storage location to hold that host's `provider.json`. |
| Theme or texture "forgets" itself | It's only saved after **Allow preferences** in the "We don't track you" banner. That's on purpose. |
| Phone shows "Can't reach the AROM network" | The network isn't running, or the phone is on another Wi-Fi. Enter laptop 1's address, or use the demo. The demo never touches the real account. |
| Editing in `AROM-Frontend\src` | It's a copy and gets overwritten by `sync.ps1`. Edit `bz-app\src`. |
| Computer-use screenshots of AROM windows | They come out blank (webview). Test with the browser preview (`?phone` for the phone layout) or WebView2 remote debugging (`WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS=--remote-debugging-port=9334`). |

---

## 15. What's new since 3 Dec 2026 (snapshot 10 Dec 2026)

Everything below was added after the rest of this file was written. **The 10 rules (§0), the zones (§4) and the invariants (§9) still apply unchanged.** Details live in the files named in each part.

### 15.1 Name: AROM
- The product is now called **AROM ("Anywhere ROM")**. The team is still Backslash Zero (\0).
- The two apps are **AROM** (store your files) and **AROM Host** (lend spare space).
- App identifiers stay `com.backslashzero.requester` / `com.backslashzero.host`, so saved data survives.
- Folder, package and API names in ROOT are **unchanged**. Don't rename anything to "arom".

### 15.2 Backend additions (all additive; full text in `CONTRACT-CHANGES.md`)
| # | Date | What changed | Modules |
|---|---|---|---|
| #4 | 3 Dec | **Fair shift hand-overs:** wake-up grace at shift start; quick "off" for hosts off by schedule; no penalty when an audit gets no answer while off by schedule; re-staging while copies are pending; downloads try hosts whose shift just started; immediate heartbeat on switch-on | 01, 03, 04 |
| #5 | 4 Dec | **Hosts store only BZ1 containers** (`400 BAD_CONTAINER` otherwise). **Owner's read key** (`HKDF(file_key, "bz/read/v1")`): upload sends `X-Read-Hash`, hosts keep `<id>.read`, and `GET /replicas/{id}` with `X-Read-Key` lets the owner read straight from a host **when the coordinator is down**. Location record also keeps `enc_name` + `sha256`. **Recovery kit** in `bzcli` (`recovery-kit`, `recover`). **Real-time mode** (`"demo_mode": false` = real IST clock). HTTPS on the LAN tested. | 01, 03, 04, 05, 10 |
| #6 | 4 Dec | **Front ends wired to the network:** hosts send CORS headers for read-only `GET`; browser recovery kit (`deriveUserKeys(..., {exportEnc:true})`, `importEncKey`), interchangeable with `bzcli` kits; AROM and AROM Host connected (15.3, 15.4) | 04, 05, apps |
| #7 | 12 Dec | **Email verification (D1), off by default:** 3 tables, `GET /api/users/me`, `POST /api/users/email/start` and `/verify`, 10-character code by email (no link), upload 403 `EMAIL_NOT_VERIFIED` only for accounts made while it's on, rate limits, SMTP over STARTTLS/TLS with the login from env; AROM sign-up, Profile, banner and upload gate (`EMAIL-SETUP.md`) | 01, config, AROM |
| #9 | 12 Dec | **A host can change its address (D4 = B1):** the heartbeat may carry `url` (`http(s)://host:port`, same rule as register, which is now that strict too); a new one replaces the host's address and emits `provider.moved`; `/api/location-changes` passes it to owners of files on that host; the agent's `--advertise-host` defaults to `auto` and re-checks its Wi-Fi address before every heartbeat; `provider.json` keeps the confirmed `url` and `port`; agent `/health` adds `url` | 01, 04 |
| #10 | 13 Dec | **Internet hardening (I1 + I2 + I3, `INTERNET-PLAN.md`):** `GET /api/clock` adds `demo_mode`, and hosts refuse `/demo/tamper|bitrot|wipe` (409 `NOT_DEMO_MODE`) unless it's true (offline/online still work: Pause); login answers 429 `RATE_LIMITED` after 10 wrong passwords per name or per address in 15 min, sign-up after 10 per address per hour (config `auth_limits`, memory only); with env `BZ_NETWORK_KEY` set, adding a host needs `X-Network-Key` (403 `BAD_NETWORK_KEY`), which the agent sends from its own env. Not purely additive (RED, approved) | 01, 04, config |
| #8 | 12 Dec | **Accounts stop showing on the LAN (D2 + D7):** `GET /api/users/salt` returns a stable stand-in salt for unknown names instead of 404, so sign-in fails like a wrong password; account names are masked (`a***@example.com`) in `/api/network` `files[].owner_name`, `/api/ledger/summary` `users[].name` and hourly `ledger.entry` memos on `/api/events`; older stored memos are masked once at start-up; new table `coordinator_meta`; `register` still answers 409 for a taken name | 01, 07, shared |
| #13 | 14 Dec | **Share links:** `POST`/`DELETE /api/files/{id}/share`, `GET /api/share/{file_id}?t=` and `/blob?t=`; only the token hash is stored; the key stays in the link's `#` part; share page at `/`; Clear Sky's Share button | 01, Clear Sky |
| #14 | 14 Dec | **One copy, placed on hosts that are on:** config `replicas` 1 + `dynamic_placement` on Oracle; standby copies handed back; lost copies re-checked when a host returns; `/api/status` adds `replicas`; relay ignores closed polls | 01, 03, config, apps |

**Known gaps (no endpoint yet):**
- deleting an account removes every file but not the user row
- share links: built (#13, 14 Dec)
- withdraw/UPI is simulated
- changing a host's hours or space needs an agent restart. Since 10 Dec a restart really applies them (`provider/README.md`), and AROM Host restarts the agent itself when it started it
- rate limits only on the email endpoints, and sessions never expire (`LAN-MVP-AUDIT.md`). **Update 13 Dec:** login and sign-up limits added (#10); sessions still never expire
- email verification is built but **off** until the network's owner sets up a mail server (`EMAIL-SETUP.md`, CONTRACT-CHANGES #7)
- Pause/Turn off uses a demo switch:
  - the desktop AROM Host calls the agent's own `POST /demo/offline|online` (token-protected, works on any network)
  - the browser build of AROM Host uses the coordinator's `/api/demo/...` route, which only works on demo networks
- a host's address can't change after registration (phones need this: `MOBILE-BACKEND.md` B1)

### 15.3 AROM (requester app): `D:\Claude\bz-app`
Rules and full detail: `bz-app\FRONTEND-HANDOFF.md` (§12–§17 cover the wiring). Every screen: `D:\Claude\AROM-Frontend\UI-DETAILS.md`.
- **Stack:** Tauri 2 (Rust + system webview), plain HTML/CSS/JS, no CDN or web fonts. One `src\` for **Windows laptop**, **Android phone** and **plain browser**.
- **Talks to the real network** (`api.js`, with `bzcrypto.js` copied from `webcrypto/`; re-copy it when module 05 changes):
  - sign-up/sign-in with keys derived on the device (the account name is the email, lowercased); sign-in also works with the **recovery-kit file**
  - real upload, download, trash/delete and verify with signed receipts
  - the Protection page shows real hosts, hours on the network clock, checks and activity
  - the **location record** (`bz-locations`, `bz-locations-since`) is kept, and live SSE events trigger a catch-up
  - **when the coordinator is down, downloads come straight from the hosts** (read key, #5)
  - network address set on the welcome and sign-in screens (`bz-server`, default `http://localhost:8000`)
- **Laptop app only** (Rust in `bz-app\src-tauri\src`, raw Windows FFI, **no new crates**):
  - `backend.rs`: "Start network on this laptop" runs `python run.py --lan` with no console; it restarts after a reboot if it was started here (`bz-net-auto`). Logs: `%LOCALAPPDATA%\BackslashZero\logs\`.
  - `remember.rs`: **Stay signed in.** Seals `{name, auth key, enc key}` (never the password) with Windows DPAPI in `%LOCALAPPDATA%\BackslashZero\remember.bin`. **Owner's decision, desktop only:** it replaces "encryption key in memory only" there. The browser build still asks for the password.
  - `localfiles.rs`: **Local page.** Downloads are saved per account in `%USERPROFILE%\AROM\<account>`, with Open, Open with, Show in folder, Copy, Copy path, Properties, Upload to AROM, Delete (to the Recycle Bin).
  - **Themes and textures on the laptop too (6 Dec):** Profile → Appearance has the same grouped picker as the phone (Base · Palettes · 60 / 30 / 10 · Background texture). The laptop keeps its amber Light; only the phone's Light is pink. Motion effects are still phone-only.
- **Phone (Android) app:**
  - layout: Home start page, floating glass pill bar (**+ Upload · Home · Storage**), Storage as a swipe page (Categories · Files · Backup), Profile and Notifications as panels
  - `demo.js` (7 Dec): on launch it asks the saved address (`GET /api/clock`, 4 s limit). If nothing answers it shows **Can't reach the AROM network** with:
    - a **Network address** field (`192.168.1.20:8000` works without `http://`) + **Connect**
    - **Explore the demo**
    - **Continue offline** (only when already signed in)
  - **Demo mode:**
    - a separate on-phone account (`bz-req-demo`, flag `bz-demo`) with the 15 sample files and 6 pretend helpers on shift hours
    - upload, download, verify and delete are replaced by local stand-ins, so nothing is sent anywhere
    - the real account (`bz-req`) is never read or changed
    - an orange **Demo · Connect** pill sits between the top buttons; **Connect** deletes the demo and checks the network again
    - Sign out and Delete account inside the demo only leave the demo
  - the default network address on Android is `http://192.168.29.96:8000` (a phone can't use `localhost`)
  - **fingerprint unlock** (`Bio.kt` in the Android project; the key is sealed by the phone's secure hardware)
  - cleartext `http://` to the LAN is allowed in **both** debug and release builds (`gen\android\app\build.gradle.kts`, `usesCleartextTraffic`)
  - Storage page and its bottom bar follow your finger when swiping Home ↔ Storage, and settle by distance and speed
- **Still simulated:** plans and billing, signed-in devices, share links, the company workspace.
- **Honest states (10 Dec):**
  - auto-backup is disabled and says "Not built yet"; **Back up now** still opens the real file picker
  - the file sheet says "Offline · last saved details, not live" when the network can't be reached, and "Unavailable: all copies are offline" when no holder is on
  - forgot-PIN no longer claims a code was emailed
- **Privacy (10 Dec):** the account name is the email, so the coordinator's access log now writes `GET /api/users/salt?name=<hidden>`.
- **A host's new address (12 Dec, CONTRACT-CHANGES #9):** AROM listens for `provider.moved` and refreshes its saved holder addresses at once, so direct downloads still find a host after its Wi-Fi gives it a new IP. The activity list says "<host> has a new address on the network. Your copies there are fine."
- **Privacy (12 Dec, CONTRACT-CHANGES #8):**
  - Other LAN devices can no longer tell from sign-in whether an email has an account.
  - Views that need no login show emails masked: `a***@example.com`.
  - Sign-up still says when an email is taken.
- **Email verification (12 Dec, CONTRACT-CHANGES #7):**
  - **Sign-up:** when the network checks emails, it asks for the 10-character code the network emailed, with resend after 60 s and "Do this later". If the mail server is down or not set up, it says so and the account is still made. If the network doesn't check emails, it says that.
  - **Profile:** the Email row and pill show the network's answer: verified, not verified, "uploads paused", or not checked. "✓ Email verified" was hard-coded before. Tapping the row opens a sheet to send and enter a code.
  - **Storage and Home:** a banner while the email isn't verified.
  - **Upload:** the upload button opens the verify sheet when the network requires verification.
  - **Demo:** shows "🧪 Demo account" and makes no email calls.
  - **Company sign-up and parental consent:** still use demo codes on screen, now labelled as demo. Before, they claimed an email was sent.

### 15.4 AROM Host (host app): `D:\Claude\bz-host`
Details: `bz-host\README.md` and `bz-app\FRONTEND-HANDOFF.md` §6.2, §12, §16–§17.
- **Sign-up:** account → email code → device (drive with real free space via `disk_space`, folder, space to offer) → hours (preset, 7×24 grid or plain words) → host rules.
- **Pages:** Home (live status), Space, Hours, Earnings (chart, estimator, simulated UPI withdraw), Account.
- **Linked to the real agent** (`link.js`, `backend.rs`):
  - the agent is still `python -m provider` from ROOT; the app shows the exact command built from its settings
  - **"Start hosting on this device"** launches it with no console; on open the app restarts a known host or adopts a running one (`agentAutoStart`)
  - it refuses a folder that doesn't hold that host's `provider.json`, so it **can't register a duplicate host**
  - **status follows the agent's `/health` (6 Dec):**
    - the app checks it every 3 s from the Rust side (`agent_health`), so the agent's CORS doesn't matter
    - `on:true` → **Hosting** (green); `on:false` → **Paused**, or **Off hours** when `scheduled_online` is false; no answer → **Agent offline** (red) with a **Start** button
    - pieces and GB come only from `/health` (`replicas`, `used_bytes`); there are no made-up numbers
    - a "Couldn't start hosting" error clears itself as soon as `/health` answers
    - when linked, it polls only the linked agent address; Windows takes ~2 s to refuse a closed port, so the connect timeout is 800 ms
  - **a running agent is linked as it is, never started twice.** The storage-folder check runs only when the app launches the agent itself.
  - **Turn off / Turn on** (`agent_switch`):
    - reads the token and `provider_id` from `provider.json` in the storage folder
    - checks that `/health` reports the same `provider_id` (otherwise a precise error)
    - calls `POST /demo/offline|online`, then re-reads `/health` so the change shows at once
  - **the provider token never reaches the web page.** Rust reads it from `provider.json` and only sends it to the matching agent on `127.0.0.1` / `localhost` (http, port ≥ 1024). The Rust code is in `backend.rs`, shared with `bz-app`.
  - **Themes and textures (6 Dec):** the same 20 themes and 21 textures as AROM, under Account → Appearance
  - while unlinked, a small simulation engine that follows `config.json`'s rules runs instead (demo only)
  - **real-mode fixes (10 Dec):**
    - **Hours and space:** saving them while linked asks to restart the agent (only one this app started), then checks that the network has the new hours and `/health` the new space. Otherwise it says to restart by hand with the command in Account → Host agent.
    - **Storage location → Change** while linked only points the app at the folder that already holds this host's `provider.json` (it checks the `provider_id`). It never says files moved; moving pieces isn't built.
    - **Only on Wi-Fi / Only while charging** are disabled while linked ("Not available with the real host agent yet"). **Start when the device turns on** is disabled everywhere.
    - **Turn off** inside your hours asks first and says what happens.
    - The browser build's pause error checks for 409 `NOT_DEMO_MODE`.
  - **This laptop's IP (12 Dec, CONTRACT-CHANGES #9):** leave it empty. The agent finds the laptop's Wi-Fi address before every heartbeat and moves the host when the router gives it a new one. A filled-in IP pins that address.
- **Not done:** Android build (§15.7), start at boot (needs `tauri-plugin-autostart`, a new dependency: ask first), real Wi-Fi detection.

### 15.5 Shared app layers (both apps)
- **Legal and privacy** (`legal.js`, `compliance.css`; full log in `bz-app\COMPLIANCE.md`):
  - Privacy, Terms, Refund/Payout, Cookie and Business pages, written for the DPDP Act 2023, IT Rules 2021 and Consumer Protection E-Commerce Rules 2020
  - consent banner ("Essential only" and "Allow preferences" with equal weight; no cookies, analytics or ads)
  - under-18 requesters need a parent's code; hosts must be 18+
  - Download my data, data request form, email preferences, one-click unsubscribe (`unsubscribe.html`, 6 templates in `bz-app\emails\`)
  - no phone number collected; no dark patterns or fake data; WCAG 2.1 AA contrast, keyboard use and screen-reader labels
  - **owner to-do:** fill in `BUSINESS` in `legal.js`, get a legal review, confirm the refund and payout promises
- **Look:** laptop = Apple Music-style sidebar; phone = Claude Duet-style glass pill bar.
  - **20 themes** (`themes.css`, shared by both apps, laptop and phone):
    - Base: System, Light, Dark, Extra dark
    - Palettes on the 90/9/1 rule: Deep sea, Rose marble, Stone indigo, Basalt, Lilac plum, Riso teal, Raw clay, Petrol ivory
    - "Exp 1–8" on 60/30/10: the same colour sets, as page 60 · cards 30 · accent 10. Cards use `--card-ink` for their text; the list of card-like elements is in the `:root[data-theme^="exp"] :is(...)` rule
  - **21 background textures + None** (`texture.js`): one canvas behind the app, drawn at half size, redrawn only on theme, texture or window-size change (no animation loop). Page backgrounds turn transparent when a texture is on; cards stay solid.
  - picker: four folding groups, only one open at a time; the moon button before sign-in cycles all 20 themes
  - phone motion (`motion.js`): sheets grow from what you tapped, hold-to-confirm for deletes, rubber band, mask reveals; real refracting glass on the bar (`glass.js`, Chromium only)
  - theme (`bz-theme`) and texture (`bz-tex`) are saved **only if preferences are allowed**; both are listed on the Cookies and storage page and removed when preferences are turned off
  - laptop status: themes, picker and textures are done (6 Dec). Motion and the Undo toast from `LAPTOP-CHANGES.md` §4 are still open; its §7 questions are answered: the laptop keeps amber Light, and texture stays per device

### 15.6 Installing and running on several laptops
- **Installed apps** on laptop 1: `D:\Claude\AROM\AROM.exe` and `AROM Host.exe`, with Start-menu shortcuts. **No NSIS installer** (from inside the Claude app it lands in a sandboxed folder).
- **Update after a change (what is used now):**
  1. In `D:\Claude\bz-app`, run `npx tauri build --no-bundle` → `src-tauri\target\release\bz-requester.exe`
  2. In `D:\Claude\bz-host`, run `npx tauri build --no-bundle` → `src-tauri\target\release\bz-host.exe` (its own target folder)
  3. Close both apps, then copy them to `D:\Claude\AROM\AROM.exe` and `AROM Host.exe`
  4. Copy them again to `share\AROM.exe` and `share\AROM-Host.exe` for other laptops
- **Android (AROM):**
  - build: `npx tauri android build --apk --debug --target aarch64` in `bz-app` → `src-tauri\gen\android\app\build\outputs\apk\universal\debug\app-universal-debug.apk`
  - install over USB (USB debugging on): `adb install -r <apk>`; `adb` is in `%LOCALAPPDATA%\Android\Sdk\platform-tools`
  - test phone: model A024, arm64
- **Laptop 1** (coordinator, `192.168.29.96`) serves `share/` on port 8770 for other laptops: the apps, `bz-host-kit.zip` (agent: `provider/` + `placement/`), `bz-sender-kit.zip` and the laptop-2 handoffs.
  - The server is started by hand: `python -m http.server 8770 --directory D:\Claude\Project1\share`.
  - It stops when that window or session closes, so check it before telling laptop 2 to download.
- **Laptop 2** is a real night-shift host (`Laptop-2`, `192.168.29.191`, agent port 9002, storage folder `E:\`). It was set up from `share/LAPTOP2-*.md` and `LAPTOP2-SSH-HANDOFF.md`.
  - **Current handoff: `share/LAPTOP2-LAN-MVP.md` (10 Dec).** The first LAN MVP milestone: new agent kit + AROM Host, real mode, upload, host-side check, SHA-256 compare, agent survives the window closing, direct read with the network down.
  - `share/LAPTOP2-THEMES.md` (6 Dec) installed the build with the status fix and the themes; it replaced `LAPTOP2-STATUS-FIX.md`.
  - `LAPTOP2-OPTIONS.md` is a tick list of every AROM Host setting for laptop 2
  - Its Claude only works in `C:\bz` and `E:\`, never stops the agent and never runs `--exit`. The user drives the app windows, because computer-use screenshots of them come out blank.
- **Two-laptop safety tests passed:** every file type, including programs and scripts, went A → hosts → A intact; hosts held only ciphertext and ran nothing (`sender_check.py`, `host_scan.py`, `peek_as_host.py`; downloads in `received/`).

### 15.7 Open plans and decisions (not built; ask the owner before starting)
- **AROM on the internet, `INTERNET-PLAN.md` (13 Dec):** the owner moved AROM from the LAN to the internet: the network on an Oracle Cloud VM, 3 more VMs as hosts.
  - **Built 13 Dec:** I1, I2, I3 (CONTRACT-CHANGES #10); I9 (nightly database backup) and the VM setup in `ORACLE-SETUP.md` + `deploy/oracle/`; I5 decided as (a): public views stay public.
  - **Waiting:** I4 email (needs the owner's mail account), I6 per-account space limit (if time).
  - **After 18 Dec:** I7 home laptops and phones as hosts (they can't be reached behind a router), I8 resumable uploads.
- **AROM on Android, `MOBILE-BUILD.md`:**
  - A1 tell phone from desktop: partly done (`IS_ANDROID` / `DESKTOP_APP` in `api.js`)
  - A2 reach the network: done (7 Dec): cleartext http, address entry, offline screen + demo
  - A3 stay signed in (Keystore): fingerprint unlock exists; no password-free reopen yet
  - A4 upload and A5 download/Local/share on the phone: open
  - New plugins (os, Keystore, FileProvider, foreground service) **need the owner's OK**.
- **Asked but not answered:** an optimised release build vs a native Rust rewrite. Nothing has started on either.
  - Optimised build: smaller and faster, with the heavy crypto moved into Rust. The debug APK is ~266 MB.
  - Native rewrite: a different UI toolkit, days of work.
- **Phone as a host:** B-1 Termux (recommended for the hackathon), B-2 agent rewritten in Rust inside AROM Host, or B-3 status viewer only.
- **Backend for phones, `MOBILE-BACKEND.md`:**
  - B1 the heartbeat may update the host's address: **built as CONTRACT-CHANGES #9 (12 Dec)**
  - B2 resumable chunked uploads
  - B3 fairer rules for phone hosts
  - B4 lighter requests
  - B5 Termux kit
  - B6 Rust agent

  Suggested order: B1 → B5 → B2 → B3.
- **Laptop app:** themes and textures are done. Still open: motion (`LAPTOP-CHANGES.md` §4), and an undo toast instead of hold-to-confirm.
- **AROM Host on Android:** not generated yet (`npx tauri android init` in `bz-host`).
- **LAN MVP spec (10 Dec), `LAN-MVP-AUDIT.md` §5:**
  - **Built (12 Dec):** D1 email verification (#7); D2 + D7 accounts and emails no longer visible to other LAN devices (#8); D4 host address change, = B1 (#9).
  - **Still waiting for the owner:** D3 resumable uploads (= B2), D5 start at boot, D6 moving a host's folder.

### 15.8 Rules for the apps (in addition to §0)
1. **Edit the source, not the copies.**
   - `bz-app\src` is the source for AROM.
   - `AROM-Frontend` is a copy of every front-end piece (AROM `src\`, AROM Host `host\src\`, demos, email templates, front-end docs, each app's `tauri.conf.json`): refresh it with `AROM-Frontend\sync.ps1`. `bz-app\web-demo` is a stale copy; re-copy it by hand before reusing it.
   - Shared files (`styles*.css`, `themes.css`, `texture.js`, `legal.js`, `compliance.css`, `unsubscribe.*`, `backend.rs`) are edited in `bz-app` and copied to `bz-host`.
2. **Same privacy rules as ROOT:**
   - The password is never stored or sent.
   - The encryption key lives in memory only. The **only** exceptions are the owner-approved DPAPI (laptop) and fingerprint (phone) seals.
   - The provider token never reaches JavaScript.
3. **No new crates, npm packages or Tauri plugins without the owner's OK.** Windows features use raw FFI. Re-check the SDK audit in `bz-app\COMPLIANCE.md` whenever a dependency is added.
4. **Desktop-only Rust is gated by `DESKTOP_APP`**, not by `window.__TAURI__`, which is also true on Android.
5. **Keep the CSP:** `default-src 'self'`, no inline scripts except the one-line `html.phone` check, `connect-src http: https:` for the LAN.
6. **Never show sample data as real.** Demo data is tagged 🧪 or lives in the separate demo account.
