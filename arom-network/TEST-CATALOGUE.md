# Backslash Zero (\0): full test catalogue (theoretical results)

> **What this is:** every test for the whole project in one place: user requirements, system requirements, functional and non-functional tests, module unit tests, end-to-end, chaos drills, manual checks and real-life scenarios (lost phone, forgotten password, and so on).
>
> **Important:** as of 2 Dec 2026 **no code exists**, only planning docs. Every "Result" below is **theoretical**: the outcome the designed logic in `CONTRACT.md`, `SCOPE.md` and the module READMEs should produce. They are predictions, not measurements. When the code is built, run the commands in §12 and replace each verdict with the real one.
>
> **Verdict key:**
> - ✅ **PASS**: the design handles it
> - ⚠️ **RISK**: the design handles it, but there's a practical risk (speed, UX, hardware)
> - ❌ **FAIL (by design)**: a known limitation from `SCOPE.md` → "cannot"; the test documents the honest outcome
> - 🧪 **STRETCH**: depends on an optional feature being built
>
> The proposed 1 GB limit has its own plan in [`UPLOAD-1GB-TEST-PLAN.md`](UPLOAD-1GB-TEST-PLAN.md). This catalogue tests the current 100 MB design.

---

## 1. Requirements

### 1.1 User requirements (UR): what a person can do

| ID | Requirement | Who |
|---|---|---|
| UR1 | Create an account with a name and password, then log in and log out | User (A) |
| UR2 | Upload a file and know that nobody else can read it | A |
| UR3 | Download my file at any hour of the day | A |
| UR4 | See where my file is stored (3 copies, coverage %) and get a signed receipt | A |
| UR5 | Press "verify my file now" and see the result | A |
| UR6 | Delete my file | A |
| UR7 | See my bill, and see it compared with Google One and Backblaze B2 | A |
| UR8 | Get my files back if my phone or laptop is lost or broken | A |
| UR9 | Register my device as a host, with the space offered and **when it's usually on** (preset, custom hours, or plain words) | Host (B) |
| UR10 | Switch my device off during my declared off-hours without being punished | B |
| UR11 | Earn credits for verified storage, and see them | B |
| UR12 | Leave the network gracefully and receive my held-back pay | B |
| UR13 | Change my hours later | B (stretch) |
| UR14 | Share a file with a link | A (stretch) |
| UR15 | Watch the whole system live on a dashboard | Judges / operator |
| UR16 | Start the whole demo with one command and reset it cleanly | Operator |

### 1.2 System requirements (SR): what the system must do

| ID | Requirement | Source |
|---|---|---|
| SR1 | Derive keys in the browser: PBKDF2-SHA256 with 600k iterations → HKDF `bz/auth/v1`, `bz/enc/v1`; per-file key `bz/file/v1` | CONTRACT §13 |
| SR2 | Compress, then encrypt each file as BZ1 (1 MiB AES-256-GCM chunks, AAD = header ‖ index), with the name encrypted | §13 |
| SR3 | The coordinator checks the container structure and sha256, but can't decrypt | §13 |
| SR4 | Place 3 copies on 3 different hosts whose hours together cover 24 h (`c1 = 1.0`), and warn when that's impossible | §6, §11 |
| SR5 | Keep the staging copy until 3 copies are stored, then delete it | Invariant 5 |
| SR6 | Merkle spot-checks (1024 B leaves, promote odd nodes), only while the host should be on | §12 |
| SR7 | Detect corrupt copies; detect unexpected offline after `grace_s` (12 s); declare lost after `lost_after_sim_h` (12 sim h) | §3 |
| SR8 | Repair back to 3 copies, preferring hosts whose hours fill the gap | §11 |
| SR9 | Never penalise a host that is off during its declared off-hours (±15 sim min boundary grace) | Invariant 3 |
| SR10 | Never serve a corrupt copy: check sha256 on download | Invariant 4 |
| SR11 | Signed receipts: ECDSA P-256, raw r‖s, canonical string, no floats | §14 |
| SR12 | Reputation EWMA (α 0.1); vetting until 10 passes; suspend below 0.2 or after 2 bad proofs | §3 |
| SR13 | Ledger: tiered pricing, payout per verified GB-hour, 50% hold while vetting, release on exit, forfeit on cheating, idempotent per sim hour | §15 |
| SR14 | Simulated clock (speed 360, start 08:00 IST at a fixed +05:30), adjustable in demo mode | §5 |
| SR15 | SSE event stream with the 15 event types in §10 | §10 |
| SR16 | The coordinator starts even when optional modules are missing (fallbacks) | Invariant 7 |
| SR17 | Reset deletes only `ROOT\data` | Invariant 10 |
| SR18 | AI parser turns plain words into a valid schedule, with a rules fallback; learned availability | §11, module 11 |

### 1.3 Non-functional requirements (NFR)

| ID | Category | Requirement |
|---|---|---|
| NFR1 | Privacy | The server never sees passwords, keys, file contents or real file names |
| NFR2 | Security | Tokens are needed on protected endpoints; provider token in both directions |
| NFR3 | Availability | The file is reachable whenever ≥ 1 holder is on; 3 copies survive the loss of any 2 hosts |
| NFR4 | Integrity | Corruption is detected within a few audit rounds |
| NFR5 | Fairness | No penalty for scheduled off-time |
| NFR6 | Portability | `provider/`, `placement/`, `shared/` use only the standard library; works on Windows + Python 3.12; provider runs on a phone (Termux) |
| NFR7 | Offline | Web pages use no CDN, web fonts or online libraries |
| NFR8 | Performance | Placement with 25 candidates < 1 s; 6 hosts start in < 20 s; a 50 MB upload/download is usable in a demo |
| NFR9 | Usability | Clear errors; colour is never the only signal; contrast ≥ 4.5:1; dashboard readable at 1920×1080 and 1366×768 |
| NFR10 | Resilience | Loops survive provider crashes and timeouts; state survives a coordinator restart; the dashboard reconnects |
| NFR11 | Honesty | Demo money scale is always labelled; nothing on the "cannot" list is claimed |
| NFR12 | Maintainability | Modules are isolated; the contract is the single source of truth; deviations are logged |

---

## 2. Account and crypto tests (modules 05, 01, 06)

| ID | Req | Test | Expected | Result | Why |
|---|---|---|---|---|---|
| AC1 | UR1, SR1 | Sign up with name + password | Account created; the server stores salt + auth-key hash only | ✅ PASS | Browser derives `auth_key` with HKDF; the password never leaves |
| AC2 | UR1 | Log in with the right password | 200 + token | ✅ PASS | The same derivation gives the same `auth_key` |
| AC3 | UR1 | Log in with the wrong password | 401, clear "wrong password" message | ✅ PASS | Coordinator README test |
| AC4 | UR1 | Log out, then reload the page | The password is asked for again | ✅ PASS | Keys live in memory only (SCOPE) |
| AC5 | SR1 | KDF test vector from CONTRACT §13 | Exact bytes match `enc_key` / `file_key` | ✅ PASS | Fixed vector; invariant 9 |
| AC6 | SR2 | Python encrypts → browser decrypts | Identical plaintext | ✅ PASS | `test.html` cross-language vectors |
| AC7 | SR2 | Browser encrypts → Python decrypts | Identical plaintext | ✅ PASS | `bz_reference.py` in e2e |
| AC8 | SR2 | Flip one byte in a chunk | GCM tag fails → decrypt error | ✅ PASS | AES-GCM authentication |
| AC9 | SR2 | Flip one byte in the header | Every chunk fails | ✅ PASS | The header is part of each chunk's AAD |
| AC10 | SR2 | Swap chunk 3 and chunk 4 | Decrypt fails | ✅ PASS | The chunk index is in the AAD |
| AC11 | SR2 | Encrypt the same file twice | Different ciphertext | ✅ PASS | A random 12 B nonce per chunk + a different file id |
| AC12 | SR2 | 0-byte file | `chunk_count` = 1, decrypts to empty | ✅ PASS | CONTRACT rule `max(1, ceil(...))` |
| AC13 | SR2 | 1 MiB + 1 byte | 2 chunks, the last is 1 byte | ✅ PASS | e2e upload list |
| AC14 | SR2 | .jpg / .mp4 / .zip | gzip skipped (flag bit0 = 0) | ✅ PASS | Skip list §13 |
| AC15 | SR2 | File name "Aadhaar scan.pdf" | Server stores only `enc_name` (base64 ciphertext) | ✅ PASS | AAD `bz/name/v1` |
| AC16 | NFR1 | Inspect every request A→C | No password, key or plaintext in any byte | ✅ PASS | Only `auth_key`, ciphertext, `enc_name` and sha256 are sent |
| AC17 | SR11 | Verify a known-good receipt in the browser | ✓ shown | ✅ PASS | `test.html` checks a sample |
| AC18 | — | Open the app over `http://<LAN-IP>:8000` on another laptop | Banner: "Encryption needs https or localhost" | ⚠️ RISK | Browsers block Web Crypto there. Fix: `localhost` or `run.py --https` |
| AC19 | — | `run.py --https` and accept the self-signed warning once | Crypto works from other laptops | ⚠️ RISK | Works, but judges see a scary browser warning |
| AC20 | UR1 | Forgot password | **Cannot recover** | ❌ FAIL (by design) | Nobody else holds the key (SCOPE "cannot") |
| AC21 | UR1 | 11th wrong password for one account (or from one address) within 15 min | 429 `RATE_LIMITED` with `retry_after_s`, even for the right password; an unknown name gets exactly the same answers; it frees after 15 min; a good login clears that name's failures | ✅ PASS | CONTRACT-CHANGES #10 I2, `TestAuthLimits`, `tests/internet_test.py` |
| AC22 | UR1 | 11 sign-ups from one address within an hour | The 11th gets 429 `RATE_LIMITED`; an hour later sign-up works again | ✅ PASS · ⚠️ everyone behind one public address (venue Wi-Fi) shares the limit: raise `auth_limits` for the event | CONTRACT-CHANGES #10 I2, `TestAuthLimits` |

---

## 3. File lifecycle tests (modules 01, 06, 03)

| ID | Req | Test | Expected | Result | Why |
|---|---|---|---|---|---|
| FL1 | UR2 | Upload a 10-byte text | 201, 3 holders, receipt | ✅ PASS | e2e |
| FL2 | UR2 | Upload a ~5 MB PDF and a JPG | 201 each | ✅ PASS | Webapp checklist |
| FL3 | UR2 | Upload 100 MB (at the limit) | 201 | ⚠️ RISK | It's at the tested ceiling. Slow on a phone |
| FL4 | UR2 | Upload 101 MB | 413 `TOO_LARGE` | ✅ PASS | `max_file_mb` = 100 |
| FL5 | SR3 | Bad sha256 header | 400 `BAD_HASH` | ✅ PASS | Coordinator test |
| FL6 | SR3 | Bad magic bytes | 400 `BAD_CONTAINER` | ✅ PASS | Coordinator test |
| FL7 | SR3 | Body length doesn't match the header | 400 `BAD_CONTAINER` | ✅ PASS | Length check §13 |
| FL8 | SR3 | Duplicate `file_id` | 409 `EXISTS` | ✅ PASS | Coordinator test |
| FL9 | SR4 | Upload with no hosts registered | 503 `NO_PROVIDERS` | ✅ PASS | Coordinator test |
| FL10 | UR3 | Download each uploaded file and compare | Byte-identical | ✅ PASS | e2e |
| FL11 | UR4 | File details | 3 holders, `coverage.c1` = 1.0, status `stored` | ✅ PASS | e2e |
| FL12 | UR5 | "Verify now" | All `pass` or `offline_expected` | ✅ PASS | e2e |
| FL13 | UR4, SR11 | Verify the receipt with Python `cryptography` | Valid; signature exactly 64 bytes | ✅ PASS | Integrity test |
| FL14 | SR11 | Receipt contains a float | Never: `coverage_bp` is an integer | ✅ PASS | §14 rule |
| FL15 | UR6 | Delete a file | Replicas become `to_remove` → `removed`; it disappears from the list | ✅ PASS | Replica statuses §7 |
| FL16 | UR6 | Delete while a holder is off | Removed when that holder comes back on | ✅ PASS | `to_remove` is kept until the host is reachable |
| FL17 | SR5 | Staging after 3 copies are stored | Staging file deleted | ✅ PASS | Invariant 5 |
| FL18 | SR5 | Upload while one chosen holder is off by schedule | Staging kept; that copy `pending`; delivered when it switches on; then staging deleted | ✅ PASS | SCOPE "Core" |
| FL19 | UR3 | Download when no holder is online | 503 `NO_HOLDER_ONLINE` + `next_online_sim` | ✅ PASS | §8 |
| FL20 | UR3 | Download while the file is still in staging | Served from staging (`X-Served-By: staging`) | ✅ PASS | §8 |
| FL21 | UR2 | Use another user's token on my file | 404/403 | ✅ PASS | (U) auth on every file route |
| FL22 | UR2 | Upload with no token | 401 | ✅ PASS | §8.10 |
| FL23 | UR14 | Share link → open in another browser | Downloads and decrypts; the key is only in the `#` part | 🧪 STRETCH | §8 share routes |
| FL24 | UR14 | Share link with a wrong `t=` token | 403 | 🧪 STRETCH | |

---

## 4. Host and schedule tests (modules 02, 04, 11)

| ID | Req | Test | Expected | Result | Why |
|---|---|---|---|---|---|
| HS1 | UR9 | Register a host with the `morning` preset | `provider.json` written; state `vetting` | ✅ PASS | Provider test |
| HS2 | UR9 | Register with custom hours Mon–Fri 09–18 | Schedule stored; `c1` alone ≈ 0.268 | ✅ PASS | Placement test (45/168) |
| HS3 | SR4 | morning + evening + night | `c1` = 1.0, `c2` = 0, no gaps | ✅ PASS | Placement test |
| HS4 | SR4 | `always` alone | `c1` = 1.0 | ✅ PASS | |
| HS5 | SR4 | Overnight Sun 22:00–06:00 | Covers Sun 22–24 and Mon 00–06 (slots 0–23) | ✅ PASS | Wrap logic |
| HS6 | SR4 | End `"24:00"` | Accepted | ✅ PASS | |
| HS7 | SR4 | Start 09:07 / end 17:52 | Rounded to 09:00 / 18:00 | ✅ PASS | 15-minute slots |
| HS8 | SR4 | start == end | Rejected | ✅ PASS | |
| HS9 | SR4 | Unknown day "funday" | Rejected | ✅ PASS | |
| HS10 | SR4 | days `["*"]` | Expands to all 7 days | ✅ PASS | |
| HS11 | SR9 | `is_online` / `near_boundary` at 13:50, 14:00, 14:10 (morning) | Online / near boundary / offline_expected | ✅ PASS | Placement test |
| HS12 | SR4 | 6 launcher hosts → choose 3 | morning + evening + a night host, `c1` = 1.0 | ✅ PASS | Placement test |
| HS13 | SR8 | Repair: keep morning + evening, first night host excluded | Picks Old-Phone-F; `c1` = 1.0 | ✅ PASS | |
| HS14 | SR8 | Repair: keep evening + night, no morning host | `c1` < 1.0; warning names the 06:00–09:00 gap | ⚠️ RISK | Expected gap (§14 gotcha) |
| HS15 | SR12 | All 6 hosts vetting | Still 3 holders, no warning (bootstrap) | ✅ PASS | |
| HS16 | SR4 | Only 2 candidates | 2 holders + warning | ✅ PASS | |
| HS17 | SR12 | Vetting limit | ≤ 1 vetting holder per file once trusted hosts exist | ✅ PASS | `max_vetting_holders_per_file` |
| HS18 | SR18 | Predictions: a "night" host predicted at 0.1 | Loses to a reliable night host | 🧪 STRETCH | |
| HS19 | NFR8 | 25 candidates | Placement < 1 s | ✅ PASS | Brute force over C(25,3) = 2,300 sets × 672 slots ≈ 1.5M checks |
| HS20 | SR9 | Host outside its hours | Data endpoints return 503 `OFFLINE`; no heartbeats | ✅ PASS | Provider test |
| HS21 | NFR2 | Wrong `X-Provider-Token` | 401 | ✅ PASS | Provider test |
| HS22 | SR6 | PUT then GET a replica | Same bytes | ✅ PASS | |
| HS23 | SR6 | PUT with a wrong sha256 | 400 | ✅ PASS | |
| HS24 | SR6 | Host lacks space | 507 `INSUFFICIENT_SPACE`; placement picks another | ✅ PASS | §9 |
| HS25 | NFR6 | Run the provider with zero pip packages | Works | ✅ PASS | stdlib only |
| HS26 | NFR6 | 3 agents on 9001–9003 side by side | All work | ✅ PASS | |
| HS27 | NFR6 | Provider on an Android phone via Termux | Works | 🧪 STRETCH | |
| HS28 | UR9, SR18 | "weekdays 9 to 6" | Mon–Fri 09–18 | 🧪 STRETCH | AI parser |
| HS29 | SR18 | "raat 10 se subah 7" (Hinglish) | Daily 22:00–07:00 overnight | 🧪 STRETCH | |
| HS30 | SR18 | "every day except Sunday 8–5" | Mon–Sat 08–17 | 🧪 STRETCH | |
| HS31 | SR18 | An ambiguous phrase | Low confidence; asks the user to confirm | 🧪 STRETCH | |
| HS32 | SR18 | LLM endpoint fails | The rules parser result is used | 🧪 STRETCH | |
| HS33 | SR18 | ≥ 25-phrase table | All pass `validate_schedule` | 🧪 STRETCH | |
| HS34 | SR18 | Learning: a host says 09–18 but is always off after 16:00 | Prediction drops; `ai.insight` "usually off after 16:00" | 🧪 STRETCH | |
| HS35 | SR18 | Too few observations | Host left out of predictions | 🧪 STRETCH | |
| HS36 | UR13 | Change hours later | Coverage re-checked; repair if a gap appears | 🧪 STRETCH | |
| HS37 | UR12 | Graceful exit | Copies re-homed first, then `exited`, held pay released | ✅ PASS | Chaos drill f |
| HS38 | B1 | The Wi-Fi router gives a host a new IP | Its next heartbeat moves it (`provider.moved`). Downloads through the coordinator, and straight from the host with the owner's record, use the new address; the old one is dead | ✅ PASS | `tests/address_test.py` 10/10, `TestHostAddress`, provider tests (CONTRACT-CHANGES #9) |

---

## 5. Integrity, liveness and repair tests (module 03)

| ID | Req | Test | Expected | Result | Why |
|---|---|---|---|---|---|
| IR1 | SR6 | Merkle test vectors §12 | Exact roots | ✅ PASS | Invariant 9 |
| IR2 | SR6 | Odd number of leaves | The last node is **promoted, not duplicated** | ✅ PASS | §12 |
| IR3 | SR6 | Audit on an honest host | Proof verifies → `pass`; reputation rises | ✅ PASS | |
| IR4 | SR7 | Tamper (ransomware) on a holder | `corrupt` within a few rounds → repair to a 4th host → 3 `stored` | ✅ PASS | Drill b, integrity test |
| IR5 | SR7 | Bit rot (one flipped byte) | Caught by an audit **or** on download (sha mismatch) → `corrupt`; never served | ✅ PASS | Drill g |
| IR6 | SR7 | Wipe a holder | `corrupt`/`lost` → repaired | ✅ PASS | Drill c |
| IR7 | SR7 | A holder is forced off while scheduled on | `suspect` after ~12 s → `lost` after 12 sim h (~2 min) → repaired | ✅ PASS | Drill d |
| IR8 | SR7 | The holder comes back after being `lost` | Its old copy → `to_remove` → `removed` | ✅ PASS | Drill d |
| IR9 | SR7 | The holder comes back while still `suspect` | Passes an audit → `stored` again | ✅ PASS | Integrity test |
| IR10 | SR9 | **Holder off by schedule for a full sim day** | **No** `suspect`, no reputation change, no pay loss | ✅ PASS | Drill e: *the core idea* |
| IR11 | SR9 | Host goes off 10 sim min after its window ends | No penalty (boundary grace 15 min) | ✅ PASS | `boundary_grace_sim_min` |
| IR12 | SR9 | Statuses near schedule edges | No flapping | ✅ PASS | `near_boundary` respected |
| IR13 | SR12 | New host passes 10 audits | `vetting` → `active` | ✅ PASS | |
| IR14 | SR12 | 2 bad proofs | `suspended`; copies repaired elsewhere; held pay forfeited | ✅ PASS | |
| IR15 | SR12 | Reputation falls below 0.2 | `suspended` | ✅ PASS | EWMA α 0.1 from 0.5 |
| IR16 | SR6 | Audit misses the 2 s deadline | Counts as a fail (slow or cheating host) | ✅ PASS | `deadline_s` |
| IR17 | NFR10 | A provider crashes mid-audit | The loop carries on; the host is treated as unexpectedly offline | ✅ PASS | Definition of done |
| IR18 | NFR3 | Two holders forced offline | Download from the third; `X-Served-By` names it | ✅ PASS | Drill a |
| IR19 | NFR3 | All 3 holders lost before repair | File status `lost` | ❌ FAIL (by design) | 3 copies survive at most 2 losses |
| IR20 | SR8 | Repair when no host can fill the gap | Repaired with `c1` < 1; `placement.gap` event | ⚠️ RISK | Warns, as designed |
| IR21 | SR8 | Break the morning host (no morning spare) | Coverage gap shown | ⚠️ RISK | Expected (§14). Demo the night host instead |
| IR22 | — | Two hosts secretly share one copy | **Not detected** | ❌ FAIL (by design) | No proof-of-replication (SCOPE) |
| IR23 | — | A host copies the ciphertext | It can, but can't read it | ✅ PASS (privacy holds) | AES-GCM |

---

## 6. Ledger and money tests (module 07)

| ID | Req | Test | Expected | Result | Why |
|---|---|---|---|---|---|
| LG1 | SR13 | Bill 100 GB | 3,000 paise | ✅ PASS | 100 × 30 |
| LG2 | SR13 | Bill 1,200 GB | 29,500 paise (₹295) | ✅ PASS | 3,000 + 22,500 + 4,000 |
| LG3 | SR13 | Bill 2,000 GB | 45,500 paise | ✅ PASS | |
| LG4 | SR13 | Bill 12,000 GB | 241,500 paise | ✅ PASS | 3,000 + 22,500 + 180,000 + 36,000 |
| LG5 | UR7 | Quote(1200) vs Google One | 65,000 paise (2 TB plan) | ✅ PASS | Config value; verify before the pitch |
| LG6 | UR7 | Quote(1200) vs B2 | 72,558 paise | ✅ PASS | 1.2 × 6.95 × 87 |
| LG7 | SR13 | Cost and margin for 1,200 GB | Cost 20,400; margin 9,100 | ✅ PASS | 1,200 × 17 |
| LG8 | SR13 | Every tier ≥ cost (17 paise) | 30/25/20/18 ≥ 17 | ✅ PASS | The lowest tier has only 1 paisa of margin, so it's thin |
| LG9 | UR11, SR9 | Host `offline_expected` for an hour | **Still earns** | ✅ PASS | Fairness invariant |
| LG10 | SR13 | Host `offline_unexpected` | Earns nothing that hour | ✅ PASS | |
| LG11 | SR13 | Vetting host | 50% of pay held | ✅ PASS | |
| LG12 | UR12 | Graceful exit | Held pay released | ✅ PASS | |
| LG13 | SR13 | Bad proof (cheating) | Held pay forfeited | ✅ PASS | |
| LG14 | SR13 | `on_sim_hour` called twice for the same hour | Nothing extra added | ✅ PASS | Idempotency |
| LG15 | NFR11 | 5 MB stored at demo scale 1000 | Billed as 5 GB; "demo scale" label on screen | ✅ PASS | |
| LG16 | SR13 | Coordinator restarts mid-hour | No double billing after the restart | ✅ PASS | Idempotency + persisted state (drill h) |
| LG17 | — | Real money / UPI payout | Not possible | ❌ FAIL (by design) | Credits only |

---

## 7. Coordinator, clock, events and launcher tests (modules 01, 09)

| ID | Req | Test | Expected | Result | Why |
|---|---|---|---|---|---|
| CO1 | SR14 | `GET /api/clock` twice, 1 s apart | Sim time advances 360 s (6 min) | ✅ PASS | speed 360 |
| CO2 | SR14 | `POST /api/clock {"advance_sim_minutes":120}` in demo mode | +2 h | ✅ PASS | |
| CO3 | SR14 | The same POST with demo mode off | Refused | ✅ PASS | (demo) routes |
| CO4 | SR14 | Times shown | ISO 8601 with `+05:30`; no `zoneinfo` | ✅ PASS | §14 gotcha |
| CO5 | — | `GET /api/network` | Keys match CONTRACT §8 | ✅ PASS | |
| CO6 | SR15 | Connect to `/api/events` | Recent events replayed, then live | ✅ PASS | |
| CO7 | SR15 | Each of the 15 event types fires in the right situation | e.g. `repair.started` on tamper | ✅ PASS | §10 |
| CO8 | SR16 | Start the coordinator with only module 01 present | Starts; `/api/clock` works; AI → 501 | ✅ PASS | Fallbacks |
| CO9 | SR16 | All modules present | They're used automatically | ✅ PASS | |
| CO10 | NFR10 | Coordinator restart mid-run | DB persists; loops resume; dashboard reconnects | ✅ PASS | Drill h, SQLite WAL |
| CO11 | — | Errors | Always `{"error":{"code","message"}}` with the matching HTTP status | ✅ PASS | §4 |
| CO12 | UR16 | `python run.py` | Coordinator + 6 hosts within 20 s; browser opens | ✅ PASS | |
| CO13 | UR16 | `--dry-run` (local and `--lan`) | Prints the commands only | ✅ PASS | |
| CO14 | SR17 | `--reset --yes` | Deletes `ROOT\data` only | ✅ PASS | |
| CO15 | SR17 | Reset pointed outside `ROOT\data` | Refused | ✅ PASS | Launcher test |
| CO16 | UR16 | Ctrl+C | Nothing left listening on 8000 or 9001–9006 | ✅ PASS | `netstat` check |
| CO17 | — | Port already in use | Clear error | ⚠️ RISK | An old `run.py` is still running (§14) |
| CO18 | — | `--lan` with teammates' laptops | Hosts register over Wi-Fi | ⚠️ RISK | Windows Firewall may block. Allow Python on private networks |
| CO19 | — | Coordinator laptop dies | **System down**; the data is on hosts but there's no metadata | ❌ FAIL (by design) | Single point of failure (SCOPE) |
| CO20 | — | Over the internet | Doesn't work | ❌ FAIL (by design) | LAN only |

---

## 8. Web app and dashboard tests (modules 06, 08)

| ID | Req | Test | Expected | Result | Why |
|---|---|---|---|---|---|
| UI1 | UR1–6 | Full manual flow: sign up → upload 3 → download → verify | All work | ✅ PASS | Webapp checklist |
| UI2 | UR4 | A holder goes offline | The file row updates live (SSE) | ✅ PASS | |
| UI3 | — | `?mock=1` with no coordinator | Pages work with fake data | ✅ PASS | |
| UI4 | NFR7 | Load pages with the internet disconnected | Fully working; no CDN or font requests | ✅ PASS | |
| UI5 | NFR9 | Statuses | Icon or text plus colour, never colour alone | ✅ PASS | R6 rules |
| UI6 | NFR9 | Text contrast | ≥ 4.5:1 | ✅ PASS | |
| UI7 | NFR9 | Browser console | No errors | ✅ PASS | |
| UI8 | UR15 | Dashboard ring at speed 360 | Shift hosts hand over at 06:00, 14:00 and 22:00 | ✅ PASS | |
| UI9 | UR15 | Coverage strip with all 6 healthy | Never 0 | ✅ PASS | |
| UI10 | UR15 | Press Off on a host that should be on | Red pulse within ~12 s, then "suspect" dots | ✅ PASS | |
| UI11 | UR15 | Ransomware button | ✗ in the feed → ↻ repair → dots turn green | ✅ PASS | |
| UI12 | UR15 | Clock buttons | Jump and change speed | ✅ PASS | |
| UI13 | NFR10 | Coordinator restart | The dashboard reconnects (EventSource) | ✅ PASS | |
| UI14 | NFR9 | Projector at 1920×1080 and 1366×768 | Readable, nothing cut off | ✅ PASS | |
| UI15 | NFR11 | Money counters | "Demo scale: 1 MB = 1 GB" label visible | ✅ PASS | |
| UI16 | — | Phone browser (web app) | Usable layout | ⚠️ RISK | No native app; not specifically tested |
| UI17 | — | `comparison.html` | Exactly one `"ours":true` row, pinned on top; no console errors | ✅ PASS | R12 |

---

## 9. End-to-end, smoke and chaos drills (module 10)

| ID | Test | Expected | Result |
|---|---|---|---|
| E1 | Smoke: start with 6 hosts at speed 3600; check clock, presets, network; shut down | All OK, clean exit | ✅ PASS |
| E2 | E2E: register + KDF vector | Match | ✅ PASS |
| E3 | E2E: upload 10 B, 1 MiB + 1, 5 MB random | 3 holders each, `c1` = 1.0, complementary hours | ✅ PASS |
| E4 | E2E: download and decrypt | Identical bytes | ✅ PASS |
| E5 | E2E: verify + receipt signature | pass / `offline_expected`; signature valid | ✅ PASS |
| E6 | E2E: staging deleted | Yes | ✅ PASS |
| D-a | Two holders offline | Served by the third | ✅ PASS |
| D-b | Ransomware on the night holder | corrupt → repaired onto Old-Phone-F, `c1` = 1.0 | ✅ PASS |
| D-c | Wipe | lost → repaired | ✅ PASS |
| D-d | Unexpected offline | suspect → lost → repaired → old copy removed on return | ✅ PASS |
| D-e | Scheduled-off for a full day | **Zero** penalties | ✅ PASS |
| D-f | Graceful exit | Re-homed, `exited`, pay released | ✅ PASS |
| D-g | Bit rot | Caught; never served | ✅ PASS |
| D-h | Coordinator restart | State persists | ✅ PASS |
| D-i | Ledger over time | Grows per sim hour; scheduled-off still earns; unexpected-off doesn't | ✅ PASS |
| E7 | The suite passes 3 times in a row | No flaky timing | ⚠️ RISK | Timing tests at speed 3600 can be flaky. Use generous timeouts |
| E8 | LAN rehearsal: pull a teammate's laptop lid | File still downloads | ✅ PASS |
| E9 | `tests/relay_test.py`: a relay host (home Wi-Fi / mobile data, #11) gets copies, answers spot-checks in time and serves downloads through the relay; an 8 MB round trip | All through the host's outbound connection | ✅ PASS (18/18, 13 Dec 2026) |
| E10 | `tests/relay_test.py`: standby host (#12) | Untouched while the laptop is on; laptop off → new uploads, missing copies and downloads go to the standby; laptop back → served by the laptop again | ✅ PASS |
| E11 | Live: `laptop-host` and `phone-host` (Echidna's Source, relay) on the Oracle network | Both online through the relay; spot-checks pass (phone: 73/0 from the background, 13 Dec 2026) | ✅ PASS |
| E12 | `coordinator/test_coordinator.py` `TestShareLinks` + live share link (#13) | Owner-only; opens with no account; wrong/missing token 404; only the token hash stored; turn off and delete end links; token hidden in the access log. Live (14 Dec): link opened in a browser, name and SHA-256 matched, turned-off link refused | ✅ PASS |
| E13 | `TestRelayTiming`, `TestAdminReinstate`, `tests/relay_test.py` (#11 fix, 14 Dec) | Spot-checks queued on a busy relay host don't fail; late answers after seeing the challenge still fail; downloads move on after 6 s; reinstate refuses hosts with bad proofs. relay_test 19/19 | ✅ PASS |
| E14 | `tests/single_copy_test.py` (#14) | One copy on a host that is on; laptop off → phone; all off → standby; laptop back → moved off the standby and deleted there; a lost copy counts again after a re-check. 10/10. Live: 76/76 phone re-checks, VPS copies retired | ✅ PASS |

---

## 10. Real-life scenarios ("what if…")

| ID | Scenario | What happens | Result |
|---|---|---|---|
| SC1 | **User's phone A is lost or destroyed** | Log in on any device with the same name + password → same key (PBKDF2 + salt from C) → download from B. Nothing important lived only on A | ✅ PASS |
| SC2 | User forgets the password | Files can't be decrypted by anyone, including us | ❌ FAIL (by design, it's the privacy trade-off) |
| SC3 | Someone steals the user's password | They can log in and read files | ⚠️ RISK | No 2FA in the prototype |
| SC4 | One host's disk dies | Detected (audit or offline) → repaired onto another host | ✅ PASS |
| SC5 | Two hosts die at once | The third still serves; repair rebuilds 2 copies | ✅ PASS |
| SC6 | All three hosts die before repair | File lost | ❌ FAIL (by design) |
| SC7 | A host turns off at night as declared | Nothing happens; it isn't penalised | ✅ PASS |
| SC8 | A host promised 09–18 but leaves at 16:00 | Unexpected offline → suspect; AI learns the real pattern (stretch) | ✅ PASS / 🧪 |
| SC9 | A host gets ransomware | Corrupt copy detected → repaired; the user never gets bad bytes | ✅ PASS |
| SC10 | A host tries to cheat (deletes data, fakes proofs) | Proofs fail → suspended → held pay forfeited | ✅ PASS |
| SC11 | A host owner snoops in their storage folder | Sees only random ciphertext with random names | ✅ PASS |
| SC12 | The coordinator operator snoops in the DB | Sees salts, auth hashes, encrypted names, sizes, sha256 | ✅ PASS (privacy) · ⚠️ file **sizes** and timing are visible |
| SC13 | Coordinator laptop crashes | Everything stops until restart; on restart the state resumes | ⚠️ RISK / ❌ if the disk is lost |
| SC14 | Wi-Fi drops during an upload | The upload fails; the user retries from the start | ⚠️ RISK | No resumable upload |
| SC15 | User downloads at 3 AM | The night host serves it | ✅ PASS |
| SC16 | Hosts' hours leave a gap (e.g. only office + student) | Warning with the gap hours; asks for another host | ✅ PASS (warns honestly) |
| SC17 | One person registers 10 fake hosts (Sybil) | Only vetting + reputation slow them down | ❌ FAIL (by design) on an open network · ✅ with a network key (CONTRACT-CHANGES #10) strangers can't add hosts at all; anyone given the key still can |
| SC18 | A host leaves politely | Copies moved first, pay released | ✅ PASS |
| SC19 | A new host joins | Vetting; at most 1 vetting holder per file; 50% pay held | ✅ PASS |
| SC20 | The venue has no internet | Everything works over LAN/hotspot (no CDN) | ✅ PASS |
| SC21 | Judge asks "can you see my files?" | No: keys only in the browser; show a ciphertext copy on a host | ✅ PASS |
| SC22 | Someone on the same Wi-Fi tries to find out which emails have accounts | Sign-in answers the same for an unknown email and a wrong password, and views that need no login show `a***@example.com` (CONTRACT-CHANGES #8, `TestPrivacy`) | ✅ PASS · ⚠️ sign-up still says when an email is taken |
| SC24 | A host laptop gets a new Wi-Fi IP in the middle of the demo | It finds its new address and tells the network in its next heartbeat; owners' saved records follow, so nothing has to be re-run (CONTRACT-CHANGES #9) | ✅ PASS · ⚠️ the coordinator laptop's own IP must stay the same |
| SC25 | Someone on the internet finds the cloud network's address and tries to add their own host, to be sent copies | 403 `BAD_NETWORK_KEY` before anything else is checked; no host is added (CONTRACT-CHANGES #10 I3, `TestNetworkKey`, `tests/internet_test.py`) | ✅ PASS |
| SC26 | Someone learns a host's token and calls its tamper, bit-rot or wipe switch | On a real network the host answers 409 `NOT_DEMO_MODE` and the copies stay intact; Pause (offline/online) still works (CONTRACT-CHANGES #10 I1) | ✅ PASS · ⚠️ the token still allows `DELETE /replicas/{id}`: keep hosts' ports private (the Oracle setup only opens them inside the cloud network) |
| SC27 | Someone tries passwords against an account from anywhere in the world | At most 10 tries per 15 min per account name and per address (CONTRACT-CHANGES #10 I2) | ✅ PASS · ⚠️ the same limit lets them keep that account locked out |
| SC23 | Someone signs up with an email that isn't theirs | With email checks on, they can't upload until they enter the code sent to that address (CONTRACT-CHANGES #7, `email_test.py`) | ✅ PASS · ⚠️ needs the owner's mail server; not yet tried with a real one |

---

## 11. Totals (theoretical)

| Section | Tests | ✅ | ⚠️ | ❌ by design | 🧪 stretch |
|---|---|---|---|---|---|
| 2 Account & crypto | 22 | 19 | 2 | 1 | 0 |
| 3 File lifecycle | 24 | 21 | 1 | 0 | 2 |
| 4 Hosts & schedules | 38 | 26 | 1 | 0 | 11 |
| 5 Integrity & repair | 23 | 19 | 2 | 2 | 0 |
| 6 Ledger | 17 | 16 | 0 | 1 | 0 |
| 7 Coordinator & launcher | 20 | 16 | 2 | 2 | 0 |
| 8 UI | 17 | 16 | 1 | 0 | 0 |
| 9 E2E & chaos | 17 | 16 | 1 | 0 | 0 |
| 10 Scenarios | 27 | 21 | 3 | 3 | 0* |
| **Total** | **205** | **170** | **13** | **9** | **13** |

\* Some scenario rows carry two verdicts. Each is counted once, by its first verdict.

**How to read this:** every ✅ is a prediction that the *design* is correct. None is proof that the *code* is correct. The ❌ rows are honest limitations already listed in `SCOPE.md`, and the pitch must never claim them.

---

## 12. Commands to turn predictions into real results (after the code exists)

```powershell
python -m unittest discover -s coordinator -p "test_*.py"
python -m unittest discover -s placement -p "test_*.py"
python -m unittest discover -s integrity -p "test_*.py"
python -m unittest discover -s provider -p "test_*.py"
python -m unittest discover -s webcrypto -p "test_*.py"
python -m unittest discover -s ledger -p "test_*.py"
python -m unittest discover -s ai_availability -p "test_*.py"
python -m unittest discover -s launcher -p "test_*.py"
python tests\smoke.py
python tests\e2e_test.py
python tests\chaos.py
python tests\internet_test.py      # CONTRACT-CHANGES #10: real mode + network key + a real host + login limits
```

Manual checks: `http://localhost:8000/webcrypto/test.html` (all PASS), web app checklist (§8), dashboard checklist (§8), LAN rehearsal (E8).
