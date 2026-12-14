# LAN MVP audit: gap matrix, changes made, and decisions for the owner

**Date:** 10 Dec 2026 · **Spec:** `AROM_HIGH_FIDELITY_LAN_MVP_CLAUDE_SPEC_WITH_EMAIL_VERIFICATION.md` (Downloads) · **Status:** audit done, the first fixes made, physical LAN test not yet run.

---

## 1. How this was checked

- **Read:** `SUPREME-README.md`, `CONTRACT.md`, `CONTRACT-CHANGES.md`, `SCOPE.md`, `MOBILE-BACKEND.md`, plus the source of `coordinator/` (users, files, providers, deps, db), `provider/` (CLI and agent), `integrity.fetch_replica`, the launcher, AROM (`bz-app\src\api.js`, `user.js`), AROM Host (`bz-host\src\host.js`, `link.js`, `core.js`, `src-tauri\src\backend.rs`).
- **Version:** there is **no git repository** in `project1`, `bz-app` or `bz-host`, so there is no branch, commit or "uncommitted changes" list. The state is the files on disk on 10 Dec 2026.
- **Tests run:** listed in §8.

## 2. Conflicts between the documents (spec §0: stop and report)

| # | Conflict | What I did |
|---|---|---|
| C1 | `CONTRACT.md` §0 says to put proposals in `CONTRACT-CHANGES.md`, but that file's header says its entries are **agreed** and override the contract. The spec says to append there only **after** approval. | Proposals are in this file (§5). Nothing was added to `CONTRACT-CHANGES.md`. |
| C2 | The spec says email flows must not reveal whether an address has an account. But AROM uses the **email as the account name**, and the existing contract already reveals it: `GET /api/users/salt?name=` answers 404 for unknown names, and `POST /api/users/register` answers 409 `EXISTS`. | `salt` fixed 12 Dec (D2, CONTRACT-CHANGES #8): unknown names get a stand-in salt and sign-in fails as a wrong password. `register` still answers 409 for a taken name. |
| C3 | `CONTRACT-CHANGES.md` #6 says "Pause uses the demo switch, so it works on demo networks only". Since 6 Dec the desktop AROM Host pauses through the agent's own token-protected `/demo/offline`, which works on any network (`SUPREME-README.md` §15.2). | #6 is append-only, so it was left as is. This file records it. |
| C4 | SUPREME rule 1 says work only inside ROOT; the spec needs AROM and AROM Host changes (P0.2). | I took your "go ahead" on this spec as permission to edit `bz-app` and `bz-host`, as in earlier tasks. Say so if that's wrong. |

## 3. Gap matrix (P0 items)

Legend: ✅ implemented and tested · 🟡 implemented, not tested on a real LAN · 🟠 partial · 🧪 simulated · ❌ missing · ⛔ blocked on an owner decision or contract change.

### P0.1 Real multi-device LAN acceptance
| Item | Status | Evidence / gap |
|---|---|---|
| Coordinator on one laptop, host agent on another, real upload and download | 🟡 | Done before with laptop 2 (`sender_check.py`, `host_scan.py`, `peek_as_host.py`; SUPREME §15.6). Not repeated today. |
| Three distinct **physical** hosts | ❌ | Only laptop 2 is a real host. A third physical device is needed. Phones as hosts are out of scope. |
| With the internet disconnected | ❌ | Never run. Nothing needs the internet at runtime (no CDN, fonts or cloud), but this is untested. |
| Real-time mode on the LAN | 🟠 | `realtime_test.py` passes on one laptop. **New:** `python run.py --lan --real` starts the network in real mode (§4). |

### P0.2 Fake or simulated paths in a real account
| Item | Status | Evidence / gap |
|---|---|---|
| AROM: upload, download, verify, delete, file list, Protection, location record | ✅ | Real calls (`api.js`). Tests: e2e, safety, resilience. |
| AROM: share links | ✅ honest | Says "Not connected yet … Nothing was shared". |
| AROM: plans and billing | 🧪 labelled | "🧪 Demo credits. No real money is charged". |
| AROM: **auto-backup** | 🧪 → **fixed** | The toggle claimed "Auto-backup is on" and "Waiting for the first run", but nothing watched folders. Now disabled and labelled "Not built yet". |
| AROM: forgot-PIN code | 🧪 → **fixed** | Said "We sent a 6-digit code to <email>" but no mail exists. Now the text says nothing was sent; the 🧪 note shows the code. |
| AROM: signed-in devices | 🟠 | Lists only this device (local data). Not a success claim, but not a real device list. |
| AROM Host: Home status, pieces, GB | ✅ | From the agent's `/health` (6 Dec fix). |
| AROM Host: **hours change while linked** | ❌ → **fixed** | The app said "restart the agent so the network gets your new hours", but a restart **ignored** `--schedule`. Now the agent applies new hours on restart (sends them to the network first), and the app restarts it and checks the network took them (§4). |
| AROM Host: **space offered change while linked** | ❌ → **fixed** | Was saved in the app only. Same restart-and-check flow; it never goes below what's stored. |
| AROM Host: **"Change" storage folder while linked** | ❌ → **fixed** | It said "Storage moved · Pieces now live in …" but moved nothing. Linked, it now only points the app at an existing folder, checks it holds this host's `provider.json`, and says clearly that no files move. Moving pieces is not built (D6). |
| AROM Host: **Only on Wi-Fi / Only while charging** | 🧪 → **fixed** | Did nothing for the real agent. Linked, they're now disabled with "Not available with the real host agent yet". The simulation still uses them, labelled 🧪. |
| AROM Host: **Start when the device turns on** | ❌ → **fixed** | Saved a setting that nothing used, while claiming "Runs quietly in the background". Now disabled: "Not available yet" (needs a plugin: D5). |
| AROM Host: **Turn off during your hours** | 🟠 → **fixed** | No warning when linked. Now it asks first and says what happens (unexpected offline; pieces re-made after 12 network hours). |
| AROM Host: email code at sign-up | 🧪 labelled | Local-only host account, labelled 🧪. The "Email verified" toast was false; it now says "Code accepted (demo: no email is sent yet)". |
| AROM Host: earnings | ✅ / 🧪 | Earned and held come from the network when linked; withdraw/UPI is simulated and labelled. |
| Real/demo boundary | ✅ | Phone demo uses its own account (`bz-req-demo`) and never calls the network. AROM Host demo tools refuse to run while linked. |

### P0.3 Reliable upload and download
| Item | Status | Evidence / gap |
|---|---|---|
| Upload streams to staging while hashing | ✅ | `routes_files.upload` streams the body, then checks sha256 and the container. |
| Coordinator Merkle step | 🟠 | Reads the whole file into memory once (`final.read_bytes()`, max 100 MB). Bounded, not streamed. |
| Browser/app encryption | 🟠 | `bzcrypto.encryptFile` builds the whole container in memory (max 100 MB). |
| Upload result is honest | ✅ | 201 returns real `status` / `good_copies`; AROM says "being placed" unless `status` is `stored`. |
| Download is hash-checked, then decrypted on the device | ✅ | Coordinator checks sha256 per holder (`fetch_replica`); AROM checks sha256 again, then AES-GCM decrypts. |
| Resumable upload | ❌ ⛔ | One `PUT`. A dropped upload starts over. Needs a contract change (D3). |

### P0.4 Host agent independent of the UI
| Item | Status | Evidence / gap |
|---|---|---|
| Agent survives the app closing | 🟡 | Spawned as its own process (`backend.rs spawn`, `CREATE_NO_WINDOW`, no job object). Not tested today: step in `share/LAPTOP2-LAN-MVP.md`. |
| Reopen adopts the running agent; no duplicate host | ✅ / 🟡 | `agentStart` links a running agent and never starts a second; a launch needs the folder's `provider.json` (`expect_id`). |
| `/health` is the source of truth | ✅ | 6 Dec fix. |

### P0.5 Honest network and file states
| Item | Status | Evidence / gap |
|---|---|---|
| File states staging / stored / degraded / lost | ✅ | Shown in the file sheet and on Protection. |
| "All copies offline" | 🟠 → **fixed** | `online_copies_now` was stored but never shown. The file sheet now says "Unavailable: all copies are offline". Download already explains `NO_HOLDER_ONLINE`. |
| Offline label on cached details | 🟠 → **fixed** | The file sheet showed old "● On now" pills while offline. It now says "Offline · last saved details, not live" and "Unknown while offline". |
| `degraded` shown as "Repairing" | 🟠 | Also shown when no eligible host exists. Small wording issue, not changed. |

### P0.6 Safety and security
| Item | Status | Evidence / gap |
|---|---|---|
| Crypto, Merkle and receipt vectors | ✅ | `webcrypto`, `integrity` and `coordinator` unit tests pass. The browser test page wasn't opened today. |
| Hosts hold only ciphertext; nothing runs | ✅ | `safety_test.py` (§8). |
| Provider token never reaches JS | ✅ | Rust reads `provider.json` and talks only to a loopback agent with a matching `provider_id`. |
| **No secrets or emails in logs** | ❌ → **fixed** | The coordinator's access log recorded `GET /api/users/salt?name=<account name>`, and AROM's account name is the email. Now logged as `name=<hidden>` (checked live). |
| Rate limits | 🟠 | Only on the email endpoints (D1, built 12 Dec). Login, register and upload still have none. |
| Sessions expire | ❌ | Tokens never expire. Not in this spec's must-list; noted. |

### P0.7 Email verification
Status: ✅ **built 12 Dec 2026** after your OK on D1 (policy (a), code-only), in `CONTRACT-CHANGES.md` #7. How to turn it on: `EMAIL-SETUP.md`.
- **Tests:** coordinator unit tests (19 email tests) and `tests/email_test.py` (14/14), using a local test mail server with STARTTLS and a login.
- **Not tested yet:** a real mail provider (no real email was sent), and a phone on the physical LAN.
- **Spec test "duplicate email registration… without account-enumeration leaks":** passes for the email endpoints and, since #8, for `salt` and sign-in. It **still fails for `register`**, which answers 409 for a taken name (kept on purpose: sign-up has to tell the person to sign in instead).

### P1 items checked
| Item | Status |
|---|---|
| Coordinator restart keeps data | ✅ SQLite WAL in `data/`; `resilience_test.py` |
| Direct host read while the coordinator is down | ✅ `resilience_test.py`; AROM falls back automatically |
| Location catch-up after a drop | ✅ in code (`catchUp` on SSE reopen); e2e covers the endpoint |
| Coordinator address can change without losing the location record | ✅ `setNetServer` only changes `bz-server` |
| Host address changes (DHCP) | ✅ D4 built 12 Dec (CONTRACT-CHANGES #9); `tests/address_test.py` |
| Host disk full | ✅ agent answers 507 `INSUFFICIENT_SPACE` (provider tests) |
| Windows Firewall guide | 🟠 the launcher prints "allow Python on private networks"; a short guide is in the laptop-2 handoff |

## 4. Changes made today (no contract change)

| File | Change | Zone |
|---|---|---|
| `provider/__main__.py` | New `apply_changes`: a restart with a new `--schedule` sends it with the existing `PUT /api/providers/{id}/schedule` first, and saves it to `provider.json` only if the network accepts it. A new `--capacity-gb` is saved unless it's below the bytes already stored (the heartbeat reports it). Network down → old values kept, with a printed reason. | 🟡 one module, no API change |
| `provider/test_provider.py` | 2 tests: applied when accepted; kept when refused or the network is down; space floor | 🟢 |
| `coordinator/__main__.py` | `HideAccountNames` log filter: access-log lines show `name=<hidden>` | 🟡 one module, no API change |
| `coordinator/test_coordinator.py` | 1 test for the filter | 🟢 |
| `launcher/main.py` | `--real` flag: writes `demo_mode: false` to `data/run-config.json` (like `--speed`); prints the mode at start | 🟡 launcher only |
| `launcher/test_launcher.py` | 1 test for `--real` | 🟢 |
| `bz-host\src\link.js` | `agentApplySettings` (restart the agent this app started, then check the network's hours and the agent's space); `gridOfSchedule`; browser-build pause checks 409 `NOT_DEMO_MODE` (was 403) | app |
| `bz-host\src\host.js` | Hours and space apply through the restart; linked storage-folder sheet (identity check, no "moved" claim); Wi-Fi/charger toggles disabled when linked; start-at-boot disabled; Turn-off warning inside your hours; honest demo email toast | app |
| `bz-host\src\core.js`, `bz-app\src\user.js` | PIN reset no longer says a code was emailed | app |
| `bz-app\src\user.js` | Auto-backup disabled and labelled "Not built yet"; file sheet shows the offline label and "all copies are offline" | app |

**Builds and checks:**
- **Built and installed:** both laptop apps (`npx tauri build --no-bundle`) into `D:\Claude\AROM`, and copied to `share\`. `share\bz-host-kit.zip` was rebuilt with the new agent.
- **Checked in the browser preview:**
  - the file-sheet labels and the auto-backup row
  - the network's hours convert back to the app's grid for all 7 presets
  - no console errors
- **Checked in the installed AROM Host:** the new functions are present (WebView2 remote debugging).
- **Android APK:** not rebuilt; the AROM changes are in the source only.
- **Not checked:** the linked-mode screens of AROM Host need a running agent. They're covered by `share/LAPTOP2-LAN-MVP.md` C and F.

## 5. Decisions for the owner (D1, D2, D4 and D7 built 12 Dec; D3, D5 and D6 not built)

### D1 · Email verification (P0.7): proposed additive design
> **Built 12 Dec 2026** (`CONTRACT-CHANGES.md` #7): policy (a), code-only (no `base_url`, no link). Differences from the proposal below:
> - **Tables:** `email_sends` became `email_attempts`, because it also counts code tries. `email_addr.must_verify` and `email_tokens.tries` were added.
> - **Error codes:** two more, `RATE_LIMITED` (429) and `EMAIL_NOT_VERIFIED` (403), to enforce the limits and policy (a).
> - **`/me`:** also returns `email_required` and `email_service`.
> - **`security: "none"`:** allowed only to a mail server on the same computer, never with a login.
> - **`ca_file`:** added for LAN relays with their own certificate.
**What exists now:** `users(id, name UNIQUE, kdf_salt, auth_hash, created_at)`, `sessions(token, user_id, created_at)` with no expiry. AROM's `name` is the lowercased email; `bzcli` and the tests use plain names. There is no email column, SMTP setting, rate limit or token store. AROM Host's "email" is a local-only account with no coordinator user.

**Proposal (all additive; existing endpoints, fields and login behaviour unchanged):**
- **New tables** (module 01, no change to existing tables):
  - `email_addr(user_id PK → users.id, email_norm UNIQUE, verified_real, created_real)`
  - `email_tokens(token_hash PK, user_id, email_norm, created_real, expires_real, used_real)`: only `sha256(token)` is stored, never the token
  - `email_sends(id, user_id, source_hash, sent_real)` for rate limits; `source_hash` is a keyed hash of the client IP, not the IP
- **New endpoints:**
  - `POST /api/users/email/start` (U) `{"email"}` → always `202 {"resend_after_s": 60}`, the same answer whether or not the address is free. If another account already verified that address, that inbox gets a "someone tried to use your address" mail instead of a code, so nothing leaks through the response.
  - `POST /api/users/email/verify` (U) `{"code"}` → `{"email_verified": true}`, or 400 with a new error code `BAD_CODE` (expired, wrong, used or replaced: one answer for all).
  - `GET /api/users/me` (U) → `{"user_id","name","email_verified","email_hint":"a***@example.com"}`.
- **Code, not link (recommended):** a link to `http://192.168.x.x:8000` opened from a phone's mail app on mobile data can't reach a LAN coordinator. Proposed: a 10-character code from a 32-letter alphabet (~50 bits), single use, 30-minute expiry, a new code replaces the old one, at most 5 wrong tries per code. Optional link for same-LAN devices, built from a configured `email.base_url`, never the Host header.
- **Limits** (config, tested): resend cooldown 60 s; 5 sends per account per hour; 20 sends per source per hour; 20 verify tries per account per hour.
- **SMTP:** Python's `smtplib` + `ssl.create_default_context()` (STARTTLS or TLS with certificate checks; no new package). New `config.json` block `email: {enabled:false, smtp_host, smtp_port, security:"starttls"|"tls", from, base_url, ...}`. The username and password come only from environment variables (`BZ_SMTP_USER`, `BZ_SMTP_PASSWORD`). Not configured → `503 EMAIL_UNAVAILABLE` (new code) and the account stays unverified.
- **Never logged:** addresses, codes and SMTP credentials (the access-log filter in §4 already hides `name=`).
- **Policy for existing accounts (your call):** (a) **grandfather**: existing accounts keep working and see a "verify your email" banner; only new accounts must verify before uploading; or (b) everyone must verify by a date you pick. Nobody is locked out silently.
- **Offline:** already-verified accounts sign in and use the LAN with no mail server. A first verification can't be delivered without a reachable SMTP server; this is documented, not worked around.
- **Demo:** the phone demo never talks to the coordinator, so it needs no bypass and can't reach real accounts.
- **Not changed:** passwords, keys, the recovery kit and the crypto vectors. Email is never used to reset a password or recover keys.
- **Tests (planned):** a small standard-library SMTP sink in the tests (Python 3.12 removed `smtpd`; `aiosmtpd` is a new package, so not used); expiry, replay, replaced codes, wrong codes, cooldown, hourly limits, no difference for taken addresses, SMTP down, nothing in logs.

**Needs from you:** OK to add the 3 tables, 3 endpoints, 2 error codes and the config block (then CONTRACT.md + CONTRACT-CHANGES.md #7 + tests); policy (a) or (b); code-only or code + link; which SMTP relay you'll use for the test.

### D2 · Account existence already leaks (C2)
`GET /api/users/salt` 404s and `register` 409s for taken names, and for AROM the name is the email. Options: (a) keep it, and document that the LAN prototype doesn't hide which emails have accounts; (b) `salt` returns a fake, stable salt for unknown names (an HMAC of the name with a server secret), so the login just fails as a wrong password. That changes an existing response (404 → 200), so it's RED. `register` would still say "taken"; hiding that needs a different sign-up flow. **Recommendation:** (b) for `salt` if you want D1's privacy promise to hold; keep `register` as is.
> **Built 12 Dec (CONTRACT-CHANGES #8), option (b):** `salt` returns a stable stand-in for unknown names, and login answers the same 401 for an unknown name and a wrong password. `register` still answers 409 for a taken name (as recommended).

### D3 · Resumable uploads (spec §7)
Use `MOBILE-BACKEND.md` B2 as written: `POST /api/files/{id}/uploads`, `PUT …/uploads/{uid}/{n}` in 1 MiB chunks, `GET …/uploads/{uid}`, `POST …/uploads/{uid}/done` with the same checks and fan-out as today's PUT, parts deleted after 1 h, old PUT kept. BZ1, Merkle and receipts are unchanged. **Needs:** your OK (contract #8).

### D4 · Host address changes (DHCP)
`MOBILE-BACKEND.md` B1: the heartbeat may carry an optional `url`, validated like registration. **Needs:** your OK (contract #7 or #9).

> **Built 12 Dec (CONTRACT-CHANGES #9):**
> - The heartbeat's `url` moves the host, emits `provider.moved`, and reaches owners' location records through `/api/location-changes`.
> - The agent's default `--advertise-host auto` re-checks its own Wi-Fi address before every heartbeat. If the coordinator is on the same laptop, it uses the laptop's main network address.
> - Register now uses the same, stricter url rule: `http(s)://host:port` only.
> - **Laptop 2:** restart its host without `--advertise-host` (or with "This laptop's IP" empty in AROM Host) to get this.

### D5 · Start at boot for AROM Host
Needs `tauri-plugin-autostart` (a new dependency) or a Windows Run-key entry written with raw FFI (no new crate). **Needs:** which one, if any.

### D6 · Moving a host's storage folder
Not built; the control no longer pretends. A safe move would be: turn off, stop the agent, copy, verify sha256 of every `.bz1`, then restart with the new `--data-dir`, then delete the old folder. **Needs:** whether it's worth building before 18 Dec.

### D7 · Account names are public on the LAN (found 12 Dec while building D1)
- **The problem:** `GET /api/network` and `GET /api/ledger/summary` need no login. `/api/network` lists every file with its owner's account name (`files[].owner_name`), and `/api/ledger/summary` lists every user's `name`. In AROM the account name is the email, so any device on the LAN can list users' email addresses, and see how many files each has.
- **Options:**
  - (a) Keep it, and say so in the privacy notes.
  - (b) Mask names in those two responses, e.g. `a***@example.com`. The field types stay the same, but the values change, so it's RED.
  - (c) Require a session for them. That breaks the dashboard's no-login view.
- **Recommendation:** (b). **Needs:** your OK (contract #8 or later).

> **Built 12 Dec (CONTRACT-CHANGES #8), option (b):** both responses show masked names.
> - **Found while building:** the live event stream `/api/events` (no login) also carried the full names, in each hourly ledger memo, and all of its stored history could be replayed. New memos are masked. Events stored before #8 are rewritten once at the next start: 3,715 on laptop 1's database.

## 6. Proposed order of work
1. **Now (done, §4):** honest states and the hours/space restart fix, with no contract change.
2. **Physical test, first milestone:** laptop 1 = coordinator (`--real`) + requester; laptop 2 = host. Upload, check `E:\` holds only `.bz1`, download with a matching SHA-256, close AROM Host and check the agent still answers. Steps: `share/LAPTOP2-LAN-MVP.md`.
3. **A third physical host** (any Windows laptop) for the three-copy test, then the internet-off run.
4. **After your answers:** ~~D1 email, D2 and D7 privacy, D4 host address~~ (built 12 Dec), then D3.
5. **Later (P2):** D5, D6, Android upload and download.

## 7. Physical test plan
The spec's 21 steps are mapped to laptop 1 and laptop 2 in `share/LAPTOP2-LAN-MVP.md`. Steps needing a third host (three distinct holders) are marked as such.

## 8. Test report (10 Dec 2026, laptop 1)
| Command | Result |
|---|---|
| `python -m unittest discover -s coordinator -p "test_*.py"` | 21 passed (20 + 1 new) |
| `… -s placement` | 18 passed |
| `… -s integrity` | 19 passed |
| `… -s provider` | 12 passed (10 + 2 new) |
| `… -s webcrypto` | 9 passed |
| `… -s ledger` | 6 passed |
| `… -s launcher` | 6 passed (5 + 1 new) |
| `… -s ai_availability` | not present (module not built; README only) |
| `python tests\e2e_test.py` | 3 passed |
| `python tests\https_test.py` | 7/7 checks passed |
| `python tests\realtime_test.py` | 3/3 checks passed |
| `python tests\chaos.py` | 9/9 drills passed (with UTF-8 output, §8.1) |
| `python tests\safety_test.py` | 16/16 checks passed (with UTF-8 output) |
| `python tests\resilience_test.py` | 12/12 checks passed (with UTF-8 output) |
| `python tests\smoke.py` | **not run:** it starts 6 demo hosts on port 8000 in the live `data/` folder, which would mix test hosts and fast-clock repairs into the real network laptop 2 uses |
| Browser crypto page `webcrypto/test.html` | not opened today |
| Physical LAN tests | not run today |

### 8.1 Note on running the system tests
With output redirected to a file, Windows uses the cp1252 code page and `chaos.py`, `safety_test.py` and `resilience_test.py` crash while **printing** `→`, `≥` or `✓`. That's the console, not the product. Run them with `$env:PYTHONIOENCODING = "utf-8"` first; with it, all three pass.

### 8.2 Re-run after D1 email verification (12 Dec 2026, laptop 1, UTF-8 output)
| Command | Result |
|---|---|
| `python -m unittest discover -s coordinator -p "test_*.py"` | 40 passed (21 + 19 email) |
| `… -s placement` / `integrity` / `provider` / `webcrypto` / `ledger` / `launcher` | 18 / 19 / 12 / 9 / 6 / 6 passed (unchanged; the crypto vectors weren't touched) |
| `python tests\email_test.py` (new) | 14/14 checks passed |
| `python tests\e2e_test.py` | 3 passed |
| `python tests\https_test.py` | 7/7 checks passed |
| `python tests\realtime_test.py` | 3/3 checks passed |
| `python tests\chaos.py` | 9/9 drills passed |
| `python tests\safety_test.py` | 16/16 checks passed |
| `python tests\resilience_test.py` | 12/12 checks passed |
| AROM email screens (browser preview, throwaway coordinator + test mail server) | sign-up code, wrong / replaced / correct code, "Do this later", upload gate, cooldown, banners, under-18 path, demo: all as expected (`bz-app\FRONTEND-HANDOFF.md` §18) |
| Installed `AROM.exe` (rebuilt) | has the email code (checked over DevTools) |
| Real mail provider, phone on the LAN, Android APK | **not done:** no real email was sent; the phone wasn't connected, so the APK is still the older build |
| `python tests\smoke.py` | not run (same reason as §8) |

### 8.3 Re-run after #8 privacy (12 Dec 2026, laptop 1, UTF-8 output)
| Command | Result |
|---|---|
| `python -m unittest discover -s coordinator -p "test_*.py"` | 44 passed (40 + 4 `TestPrivacy`) |
| `… -s placement` / `integrity` / `provider` / `webcrypto` / `ledger` / `launcher` | 18 / 19 / 12 / 9 / 6 / 6 passed |
| `python tests\e2e_test.py` | 3 passed |
| `python tests\email_test.py` | 14/14 checks passed |
| `python tests\https_test.py` / `realtime_test.py` | 7/7 / 3/3 checks passed |
| `python tests\chaos.py` | 9/9 drills passed |
| `python tests\safety_test.py` / `resilience_test.py` | 16/16 / 12/12 checks passed (resilience drives the updated `bzcli`) |
| Start-up masking on a **backup copy** of laptop 1's database (the live file wasn't touched) | 3,715 stored ledger events masked in 0.04 s; afterwards no stored event contains any of the 6 account names; the second start does nothing. The copy was deleted. |
| Live database | not changed yet: it's masked when the coordinator next starts |

### 8.4 Re-run after #9 host address change (12 Dec 2026, laptop 1, UTF-8 output)
| Command | Result |
|---|---|
| `python -m unittest discover -s coordinator -p "test_*.py"` | 47 passed (44 + 3 `TestHostAddress`) |
| `… -s provider` | 15 passed (12 + 3 address tests) |
| `… -s placement` / `integrity` / `webcrypto` / `ledger` / `launcher` | 18 / 19 / 9 / 6 / 6 passed |
| `python tests\address_test.py` (new) | 10/10 checks passed. The host went from `127.0.0.1:9481` to `192.168.29.97:9489` by itself (auto address, new port standing in for a new IP). |
| `python tests\e2e_test.py` | 3 passed |
| `python tests\email_test.py` / `https_test.py` / `realtime_test.py` | 14/14 / 7/7 / 3/3 checks passed |
| `python tests\safety_test.py` / `resilience_test.py` | 16/16 / 12/12 checks passed |
| `python tests\chaos.py` | 9/9 drills passed |
| AROM in the browser preview, scratch network | A host moved while AROM was open. Without a reload, AROM's saved holder address changed to the new one, and Protection → Recent activity said "Lab-PC-A has a new address on the network. Your copies there are fine." No console errors. |
| **Found:** laptop 1's own address | DHCP changed laptop 1's Wi-Fi IP from `192.168.29.96` (in the guides) to `192.168.29.97`. #9 covers hosts, not the coordinator: laptop 2 and phones must be pointed at the new address, or the router can reserve one address for laptop 1. |
