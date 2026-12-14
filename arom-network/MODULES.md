# Backslash Zero (\0): what each module does

> A plain-language guide to all 12 modules. For exact APIs and rules see `CONTRACT.md`; for each module's build plan see its folder's `README.md`.
>
> **Status (3 Dec 2026):** the backend is built and tested: 01, 02, 03, 04, 05, 07, 09 and 10. Still to do: 06 web app and 08 dashboard (front end, later), 11 AI and 12 pitch. Each module's README has a Status section.

---

## The big picture

People on the same Wi-Fi store files on each other's spare disk space:

- **A, the user** (a browser): encrypts the file and uploads it.
- **C, the coordinator** (one laptop): picks 3 hosts and keeps checking them.
- **B, the hosts** (other laptops or phones): each holds one encrypted copy.

The 3 hosts are chosen so that **their usage hours together cover 24 hours**. At any hour at least one of them is on.

```
 A  Browser ──(05 encrypts, 06 is the screen)──▶  C  Coordinator (01)
                                                   │ 02 picks 3 hosts by their hours
                                                   │ 03 checks, detects, repairs
                                                   │ 07 bills users, pays hosts
                                                   │ 11 learns real hours (AI)
                                                   ▼
                                         B  Hosts (04) ×3
 08 Dashboard shows it all live · 09 starts everything · 10 tests it · 12 pitches it
```

---

## Module summary

| # | Module | Folder | One line | Model · effort | Priority |
|---|---|---|---|---|---|
| 01 | Coordinator | `coordinator/`, `shared/config.py`, `shared/clock.py` | The central server that everything talks to | Sonnet · high | Core |
| 02 | Placement | `placement/`, `shared/presets.json` | Decides which 3 hosts get each file | Sonnet · high | Core |
| 03 | Integrity | `integrity/`, `shared/merkle.py` | Checks hosts still have the data and fixes what breaks | Opus · high | Core |
| 04 | Provider | `provider/` | The program a host runs to lend its disk | Sonnet · medium | Core |
| 05 | Web crypto | `webcrypto/` | Encryption in the browser | Opus · high | Core |
| 06 | Web app | `webapp/` | The website users use | Sonnet · medium | Core |
| 07 | Ledger | `ledger/` | Bills and earnings (demo credits) | Sonnet · medium | Core (small) |
| 08 | Dashboard | `dashboard/` | The live screen judges watch | Sonnet · high | Core |
| 09 | Launcher | `launcher/`, `run.py` | One command to start, stop or reset everything | Sonnet · low | Core |
| 10 | Tests | `tests/` | Joins the parts together and proves they work | Opus · high | Core |
| 11 | AI availability | `ai_availability/` | Understands hours in plain words; learns real hours | Sonnet · high | Stretch (recommended) |
| 12 | Pitch | `pitch/` | Script, slides, Q&A, submission text | Sonnet · medium | Core |

---

## 01 · Coordinator: the hub

**What it is:** the FastAPI server on the main laptop (port 8000). Every other part talks to it.

**What it does:**
- Handles **user accounts**: sign-up and login. It stores only a salt and a hash of the browser-derived auth key, never the password.
- **Receives uploads**: it checks the encrypted container's structure and sha256 (it can't decrypt it), keeps a temporary "staging" copy, and asks Placement for 3 hosts.
- **Serves downloads**: it fetches from any online holder, checks the sha256, and passes the bytes on.
- Owns the **database** (SQLite): users, sessions, providers, files, replicas, audits, ledger, events.
- Owns the **simulated clock** (speed 360: a day ≈ 4 minutes), so hosts switch on and off by their schedules during the demo.
- Streams **live events** (Server-Sent Events) to the web app and dashboard.
- Runs the background loops (audit, repair, billing) by calling the other modules.
- **Has fallbacks:** if an optional module is missing, it still starts.

**Why it matters:** without it nothing connects. It's the single point of failure, which the docs openly state.

---

## 02 · Placement: who stores what

**What it is:** a pure-Python library (standard library only) for schedules and choosing hosts.

**What it does:**
- Reads **schedules** such as `morning 06–14` or `office Mon–Fri 09–18` and turns them into a week of 672 fifteen-minute slots.
- Validates schedules: 15-minute steps, `24:00` allowed, overnight windows like 22:00–06:00.
- Computes **coverage**:
  - `c1` = share of the week with ≥ 1 holder on (the goal is 100%)
  - `c2` = share with ≥ 2 holders on
  - `expected` = the same idea weighted by AI predictions
- **Chooses 3 holders** whose hours together cover 24 h, with limits: at most 1 new (vetting) host per file, and it prefers reliable hosts.
- For **repairs**, it keeps the surviving holders and picks the host that best fills the gap.
- Answers "is this host supposed to be on now?" and "is it near the edge of its window?" That answer is what keeps scheduled off-time from being penalised.
- **Warns** with the exact gap hours when full coverage is impossible.

**Why it matters:** this is the team's core idea, different usage hours covering the whole day, written as code.

---

## 03 · Integrity: trust, but verify

**What it is:** the "security guard" loops plus the Merkle-proof maths.

**What it does:**
- **Delivers** each file from staging to its 3 hosts, retries hosts that are off, and deletes staging once 3 copies are stored.
- **Spot-checks (audits):** asks a host for random 1 KB pieces plus a Merkle proof. The proof shows the host still has the real data without re-downloading it. It only checks hosts that **should** be on right now.
- **Liveness:**
  - a host that misses heartbeats while it promised to be on → `suspect` (~12 s)
  - still missing after 12 simulated hours → its copies are `lost`
- **Detects corruption** (ransomware, bit rot, a wiped disk) → marks the copy `corrupt`.
- **Repairs:** makes a new copy on another host whose hours fill the gap, getting back to 3.
- **Reputation:** a score from 0 to 1. New hosts stay in "vetting" until they pass 10 checks. Cheaters get suspended.
- **Signed receipts:** an ECDSA-signed statement of where the file is stored, for the user's "verify" button.

**The golden rule it enforces:** a host that is off during its **declared** off-hours is **never** penalised.

---

## 04 · Provider: the host agent

**What it is:** a small program (standard library only, so it can run on an old Android phone through Termux) that a host runs to lend disk space.

**What it does:**
- **Registers** with the coordinator: name, space offered, and its **usage hours** (preset or custom).
- **Stores** encrypted copies (`PUT`/`GET`/`DELETE /replicas/...`) and checks each one's sha256.
- **Answers audits** with Merkle proofs.
- Sends **heartbeats** every 3 seconds while it's "on".
- **Follows its schedule:** outside its hours it acts switched off (503 `OFFLINE`, no heartbeats).
- Has a small **status page** and **demo switches**: off, on, tamper, bit rot, wipe.
- Uses a **token** for every request in both directions.

**Why it matters:** this is the "B" in the system. It can never read what it stores, because it only holds ciphertext.

---

## 05 · Web crypto: privacy lives here

**What it is:** the encryption code that runs **in the user's browser** (`bzcrypto.js`), plus a matching Python version and a self-test page.

**What it does:**
- Turns the **password into keys** inside the browser: PBKDF2 with 600,000 rounds, then HKDF into a login key and an encryption key. The password never leaves the device.
- Gives each file its own key.
- **Compresses** with gzip (skipped for photos and videos, which are already compressed), then **encrypts** in 1 MiB chunks with AES-256-GCM into the "BZ1" format.
- **Encrypts the file name** too.
- **Decrypts** on download.
- **Verifies receipts** in the browser.
- A **Python reference copy** produces identical output, so tests can act as the browser. A **test page** checks fixed test vectors and cross-language compatibility.

**Why it matters:** it's the reason the server and the hosts never see passwords, keys, file contents or real file names. It's RED zone: only change it with Opus and the team's approval.

---

## 06 · Web app: what the user sees

**What it is:** the website at `http://localhost:8000/`, with no CDNs or online fonts, so it works without internet.

**What it does:**
- Sign up, log in, log out. Keys are kept in memory only, so a reload asks for the password again.
- **Upload** (encrypted by module 05 first), **download** (decrypted in the browser), **delete**.
- A file list with **live status**: stored, degraded, which 3 hosts, coverage %.
- A **"Verify my file now"** button and a receipt check (✓ or ✗).
- Shows the **bill** and the comparison with Google One and Backblaze B2.
- **Host sign-up** form asking for usage hours (preset, custom, or plain words via AI).
- A warning banner when the page isn't secure (plain http on a LAN IP), because browsers block encryption there.
- A **mock mode** (`?mock=1`) to work on the design without a server.

---

## 07 · Ledger: the money (demo credits)

**What it is:** billing and earnings. All amounts are in **paise** and are demo credits only, not real money.

**What it does:**
- **Bills users** per GB-month in tiers: 30 / 25 / 20 / 18 paise per GB for the bands up to 100 GB, up to 1,000, up to 10,000, and above.
- **Pays hosts** 5 paise per GB-month for **verified** storage, counted per hour:
  - hours a host is **scheduled off still count**
  - **unexpected** outages earn nothing
- **Holds back 50%** of a new host's pay, released on a graceful exit and forfeited for cheating.
- **Quotes** compare our price with Google One and Backblaze B2 (example: 1,200 GB = ₹295/month).
- **Demo scale:** 1 MB is billed as 1 GB so the counters visibly move, and it's always labelled on screen.
- Safe to run twice for the same hour, so there's no double billing.

---

## 08 · Dashboard: the show

**What it is:** a live page at `/dashboard/` for the projector. Judges watch this.

**What it does:**
- A **24-hour ring** showing each host's hours and the clock moving. You can see hosts hand over at 06:00, 14:00 and 22:00.
- **Copies per file** and a **coverage strip**.
- A **live feed** in plain sentences with icons: "✓ proof passed", "✗ corrupt copy found", "↻ repaired".
- **Counters**: files, GB stored, credits billed and earned.
- **Demo buttons**: switch a host off or on, "ransomware" a copy, bit rot, wipe, jump the clock.
- Readable on a projector (1920×1080 and 1366×768). Colour is never the only signal, and it reconnects automatically if the server restarts.

---

## 09 · Launcher: one command

**What it is:** `run.py` and helpers.

**What it does:**
- `python run.py` starts the coordinator and **6 demo hosts** with different hours, then opens the web app and dashboard:
  - Lab-PC-A: morning 06–14
  - Hostel-Laptop-B: evening 14–22
  - Library-Desktop-C: night 22–06
  - Faculty-PC-D: office Mon–Fri 09–18
  - Student-Laptop-E: student 17–01
  - Old-Phone-F: night 22–06, the spare
- `--lan` runs the coordinator only and prints the command teammates run on their laptops.
- `--https` gives a self-signed certificate so other laptops' browsers can encrypt.
- `--speed`, `--providers`, `--no-browser`, `--dry-run`.
- `--reset --yes` wipes **only** the `data/` folder and refuses anything outside it.
- Ctrl+C shuts everything down cleanly.

---

## 10 · Tests: make it one system

**What it is:** integration tests, failure drills, and the demo runbook. It's the only module allowed to touch others' code, and only to fix integration bugs.

**What it does:**
- Runs every module's unit tests.
- **Smoke test:** start everything, check the basics, shut down.
- **End-to-end test:** register → upload 3 files → check placement → download → verify → staging deleted. It uses the Python crypto copy to act as the browser.
- **Chaos drills a–i:**
  - a. two hosts offline
  - b. ransomware
  - c. a wiped host
  - d. a host that vanishes
  - e. **scheduled-off hosts are never penalised**
  - f. graceful exit
  - g. bit rot
  - h. coordinator restart
  - i. ledger correctness
- A LAN rehearsal with teammates' laptops, plus performance numbers.
- Writes **`DEMO.md`**: the exact 3-minute stage script, a backup plan for each step, and a go/no-go list.

---

## 11 · AI availability: the "AI" tag (stretch, recommended)

**What it is:** an optional module. The coordinator works the same without it.

**What it does:**
- **Plain-words hours:** "weekdays 9 to 6" or "raat 10 se subah 7" (Hinglish) → a valid schedule. It uses an LLM if one is set up, and always has a **rules-based fallback** that works offline.
- **Learns real hours** from heartbeats: for each host and each 15-minute slot, how likely it is to be on.
- Feeds those predictions to Placement, so hosts that keep their promises are preferred.
- Posts **insights** such as "says 09–18, usually off after 16:00".

**Why it matters:** the hackathon is tagged AI, and this lifts the project's relevance score (7.3 instead of 6.0 in `comparison.html`).

---

## 12 · Pitch: telling the story

**What it is:** everything for presenting, in `pitch/`.

**What it does:**
- The **pitch script** and **slides**.
- **Judge Q&A**: likely questions with honest answers ("Can you see my files?" "What if 2 devices die?").
- The **submission text** for the hackathon form.
- Rules:
  - never claim anything on `SCOPE.md`'s "cannot" list
  - mark outside prices "as of <date>"
  - use plain language

---

## How a file travels through the modules

1. **06** The user picks a file → **05** compresses and encrypts it in the browser.
2. **01** receives the ciphertext, checks it, and stages it.
3. **02** picks 3 hosts whose hours cover 24 h.
4. **03** delivers the copies to **04** on each host, then deletes staging.
5. **03** keeps spot-checking during each host's on-hours, and repairs anything lost or corrupt.
6. **07** bills the user and pays the hosts every simulated hour.
7. **11** learns who really keeps their hours and improves step 3 next time.
8. **08** shows all of it live. **09** started it. **10** proved it works. **12** explains it to the judges.
