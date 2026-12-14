# Module 10: Integration, end-to-end tests, chaos drills, demo runbook

| | |
|---|---|
| **Model** | Opus 5.5 |
| **Effort** | high; use **xhigh** for the final pre-demo run |
| **Priority** | Core. **Start after 01 and 03 report done** (others can join as they finish). |
| **Time budget** | 2–3 h, plus fixes as needed |
| **Depends on** | Everything |

## Read first
1. `../README.md`, `../CONTRACT.md` (all), `../SCOPE.md`
2. Every module README's **Status** section. Note what each module says works, and what doesn't.

## Your job
Make the separately-built parts work as **one** system, prove it with automated tests, and write the exact demo runbook the team will follow on stage. You're the only module allowed to touch other modules' code, and **only to fix integration bugs**:
- Keep each fix small.
- Explain it in `CONTRACT-CHANGES.md` (if it touches the contract) and in the affected module's README under **"Integration notes"**.

## You own
`tests/`: `e2e_test.py`, `chaos.py`, `smoke.py`, `DEMO.md`, `helpers.py`, and any fixtures.

## Tasks, in order

### 1. Unit tests
Run every module's unit tests. Record pass/fail per module in your Status.

### 2. Smoke test (`tests/smoke.py`)
- Start `python run.py --providers 6 --speed 3600 --no-browser` as a subprocess.
- Wait until 6 hosts are registered.
- Check `/api/clock`, `/api/presets`, `/api/network`.
- Shut down cleanly.

### 3. End-to-end test (`tests/e2e_test.py`)
Use `webcrypto/reference/bz_reference.py` to act as the browser (same KDF and BZ1 format).
- **Setup:** register and log in a user; check the KDF vector from CONTRACT §13.
- **Upload** 3 files: 10 bytes of text, 1 MiB + 1 byte, and a 5 MB random file.
- **Placement:** each has 3 holders with `coverage.c1 == 1.0`, and holder hours are complementary (morning/evening/night with the launcher defaults).
- **Download** and decrypt each → identical bytes.
- **Verify** → all `pass` or `offline_expected`. The receipt signature verifies with `cryptography` over `receipt_canonical`.
- **Staging** is deleted once 3 copies are stored.

### 4. Chaos drills (`tests/chaos.py`)
Each drill prints PASS/FAIL with timings. Use `--speed 3600` and short timeouts.

| Drill | What to check |
|---|---|
| a. Two holders forced offline (`/api/demo/.../offline`) | Download still works from the third; `X-Served-By` names it |
| b. Ransomware: `tamper` on a holder | Within a few audit rounds: `corrupt` → repair onto a spare → 3 `stored` again. **Pick the night device** so the spare (Old-Phone-F, also night) keeps `c1 == 1.0`. |
| c. `wipe` on a holder | `corrupt`/`lost` → repaired |
| d. A holder unexpectedly offline (forced offline while scheduled on) | `suspect` within ~`grace_s` → `lost` after `lost_after_sim_h` sim hours → repaired. Then bring it back → its old copy is removed. |
| e. **Scheduled-off holders** | **No** penalties, no `suspect`, reputation unchanged. Run through one full simulated day. *The core idea must hold.* |
| f. Graceful exit of a holder | Its copies are re-homed, then the state is `exited` and the held pay is released |
| g. Bit rot on a holder | Caught by an audit or on download (sha mismatch → `corrupt`); never served to the user |
| h. Coordinator restart mid-run | State persists; loops resume; dashboard reconnects |
| i. Ledger | Bills grow per sim hour; a host that is off by schedule still earns; a host unexpectedly off doesn't |

### 5. Browser pass (manual, write the results in Status)
Run the web app and dashboard on the coordinator laptop via `http://localhost:8000`.
- Sign up, upload, download, verify.
- Dashboard ring + feed during drills b and d.
- Pick and document the **secure-context** solution for other laptops (see `../webcrypto/README.md`).

### 6. LAN rehearsal
- `python run.py --lan` on one laptop; 2–3 teammates' laptops run the provider command.
- Upload from the coordinator laptop. Pull a teammate's laptop lid → the file still downloads.
- Note firewall or Wi-Fi issues and their fixes in `DEMO.md`.

### 7. Write `tests/DEMO.md`: the exact 3-minute demo
- Setup checklist the night before: charged laptops, hotspot, `python run.py --reset --yes`, pre-made sample files, browser zoom 125%.
- **Script** (who clicks what, and what to say), timed:
  1. hook
  2. upload
  3. "a copy is gibberish"
  4. a device goes off by schedule and nothing breaks
  5. ransomware on a host → self-heals
  6. a device that promised to be on vanishes → repaired
  7. money + AI insight (if module 11 shipped)
- A recovery plan for each step that might fail, plus the backup video.
- A final **go/no-go** list.

### 8. Performance sanity
- Time to upload and download a 50 MB file on one laptop.
- Audit latency (p50/p95).
- CPU use with 6 hosts. Write the numbers in Status.

## Definition of done
Smoke + e2e + all chaos drills pass three times in a row. `DEMO.md` has been rehearsed once with the team.

## Status (3 Dec 2026, one full run)
- **Unit tests per module:** all pass, 85 tests.
  - coordinator 20, placement 18, integrity 19, provider 8, webcrypto 9, ledger 6, launcher 5
  - plus the browser `webcrypto/test.html`: 28/28
- **Smoke (`tests/smoke.py`):** PASS. 6 hosts registered 2.5 s after `python run.py`; clean shutdown.
- **E2E (`tests/e2e_test.py`):** PASS (3 tests).
  - 3 files (10 B, 1 MiB + 1, 5 MB) placed on morning/evening/night hosts with c1 = 1.0.
  - Delivered as shifts came round; staging deleted; downloaded and decrypted byte for byte.
  - Verify → pass/offline_expected; receipts signed and verified.
  - The server's DB and staging contain no password, plaintext or file name.
- **Chaos drills a–i (`tests/chaos.py`):** **9/9 PASS** in one run.
  - drill b repaired onto Old-Phone-F in about 12 s, with coverage back to 100%
  - drill e: a full sim day with 0 suspect and 0 failed audits
- **Integration fixes made here** (CONTRACT-CHANGES #4): wake-up grace, quick-off, no penalty without an answer while off by schedule, re-staging between non-overlapping shifts, immediate heartbeat on switch-on.
- **Helpers:**
  - `tests/helpers.py` runs an isolated system on ports 8100+/8200+, so it never touches `ROOT/data`.
  - `tests/bzcli.py` is the command-line user app.
  - `tests/LAN-TEST.md` is the two-laptop guide.
  - `tests/DEMO.md` is a draft runbook until the front end exists.
- **Secure-context decision:** browsers on other laptops need `python run.py --https`, or use `localhost` on the coordinator laptop.
- **Performance:** upload of 3 files (≈6 MB) 0.88 s; browser 20 MB encrypt 148 ms / decrypt 66 ms. A 50 MB timing and audit p50/p95 aren't measured yet.
- **Safety test (`tests/safety_test.py`):** 16/16 PASS.
  - **Files sent:** 16 kinds, including a real `.exe` and `.bat`/`.ps1`/`.py` canary scripts.
  - **What hosts hold:** only `<id>.bz1`/`.leaves` ciphertext, with no plaintext or file names, and no program or child process ever started.
  - **Raw program pushed to a host:** a raw `.exe` sent straight to a host is refused (`BAD_CONTAINER`).
  - **Bad copies:** tampered, swapped or truncated copies fail decryption on the sender, so the user never gets them.
- **Two-laptop split:**
  - **Sender laptop:** `tests/sender_check.py`, using `share/bz-sender-kit.zip` and `share/SENDER-TEST.md`.
  - **Host laptop:** `tests/host_scan.py`.
  - **LAN rehearsal from the host laptop itself:** all PASS.
- **4 Dec, real two-laptop test passed:**
  - **Laptop 1:** coordinator + sender.
  - **Laptop 2:** 3 hosts.
  - **Result:** 16 file types, including `.exe` and scripts, were stored only as ciphertext on laptop 2 and returned identical.
- **Later fixes (CONTRACT-CHANGES #5):**
  - **`resilience_test.py`:** the owner can download straight from hosts with the coordinator down. A recovery kit restores access after a forgotten password.
  - **`https_test.py`:** HTTPS on the LAN address works.
  - **`realtime_test.py`:** real-time mode works.
- **Email verification (12 Dec, CONTRACT-CHANGES #7):**
  - **`email_test.py`:** 14/14 PASS. It runs a real coordinator process with a STARTTLS test mail server that needs a login. It checks the old account vs new account rules, code-only mail (no link, Host header ignored), wrong / used / correct codes, the mail server going down, restarts, and that logs and the database hold no codes or secrets.
  - **`smtp_sink.py`:** a stdlib test mail server (EHLO, STARTTLS, AUTH PLAIN/LOGIN, MAIL/RCPT/DATA) used by the email tests. `python tests\smtp_sink.py --port 2525` prints each email it gets. **Test only:** it delivers nothing.
- **A host's new address (12 Dec, CONTRACT-CHANGES #9):**
  - **`address_test.py`:** 10/10 PASS (ports 8480, 9481–9483, 9489). A host registered at one address comes back at another. It uses the default `--advertise-host auto`, so it finds its own Wi-Fi address, and a new port stands in for a new IP. Its next heartbeat moves it, and the network announces `provider.moved` once. The host's `provider.json` keeps the new address. Downloads work through the coordinator (the moved host is the only one on) and straight from the host with the owner's updated location record. The old address is dead, and a heartbeat without the host's token can't move it (401).
- **Not done:** browser pass (no web app/dashboard yet), LAN rehearsal with a real second laptop (`LAN-TEST.md`), three runs in a row.
- **Go / no-go:** backend GO; demo NO-GO until the front end and a LAN rehearsal are done.
