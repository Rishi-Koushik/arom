# Backslash Zero (\0)

**Team:** Backslash Zero · **Project:** Backslash Zero
**Event:** Hack With Hyderabad 4.0. Organised by Devnovate with Hack With India at the Microsoft Office, Hyderabad, on 18 Dec 2026. It is an **8-hour**, in-person, AI-tagged hackathon for teams of 2–6. Registration closes 12 Dec 2026.

> **Pitch.** Your files are encrypted on your own device, then kept as **3 copies on 3 devices whose usage hours together cover all 24 hours**. When one device is off, another is on, so the file is reachable at any time. If a device dies or cheats, the network notices and makes a new copy elsewhere. Hosts earn credits for spare space they already own.

This folder is the whole project. Each module has its own folder with a `README.md` that tells **one Claude model** exactly what to build. The modules fit together through **`CONTRACT.md`**.

| File | What it is |
|---|---|
| `CONTRACT.md` | Shared rules: APIs, data formats, DB, crypto, test vectors. **Every model reads it.** |
| `SCOPE.md` | What the first prototype (LAN / same Wi-Fi) **can and cannot** do |
| `SUPREME-README.md` | **One-file guide for any model making changes**: rules, safe/unsafe zones, step-by-step recipes, quick reference |
| `comparison.html` | Benchmark vs 63 hackathon winners, with Backslash Zero pinned at the top |
| `docs/background/` | Earlier design notes (handoff + benchmark report) |

---

## 1. Which model gets which file

Open **one new Claude Code session per row**, in the folder `D:\Claude\project1`. Pick the model and effort shown, then paste the prompt below with the README path filled in.

| # | Module | Send this file | Model | Effort | Priority |
|---|---|---|---|---|---|
| 01 | Coordinator core (server, DB, API, events, clock) | `coordinator/README.md` | **Sonnet 5.5** | high | Core |
| 02 | Schedule-aware placement (picks the 3 devices) | `placement/README.md` | **Sonnet 5.5** | high | Core |
| 03 | Integrity: Merkle proofs, audits, repair, receipts | `integrity/README.md` | **Opus 5.5** | high | Core |
| 04 | Provider (host) agent, stdlib only | `provider/README.md` | **Sonnet 5.5** | medium | Core |
| 05 | Browser crypto library (AES-GCM, KDF, BZ1) | `webcrypto/README.md` | **Opus 5.5** | high | Core |
| 06 | User web app | `webapp/README.md` | **Sonnet 5.5** | medium | Core |
| 07 | Ledger: billing and host earnings | `ledger/README.md` | **Sonnet 5.5** | medium | Core (small) |
| 08 | Live dashboard (24-hour ring, copies, audits) | `dashboard/README.md` | **Sonnet 5.5** | high | Core |
| 09 | Launcher + LAN setup + demo reset | `launcher/README.md` | **Sonnet 5.5** | low | Core |
| 10 | Integration, end-to-end tests, demo runbook | `tests/README.md` | **Opus 5.5** | high (xhigh for the final run) | Core, **runs last** |
| 11 | AI: plain-language hours + learned availability | `ai_availability/README.md` | **Sonnet 5.5** | high | Stretch (recommended: the event is AI-tagged) |
| 12 | Pitch script, slides, judge Q&A | `pitch/README.md` | **Sonnet 5.5** | medium | Core (no code) |

**Why this split:**
- **Opus** takes the three places where a subtle mistake silently breaks everything: proofs and repair (03), browser cryptography (05), and final integration (10).
- **Sonnet** takes everything that is well specified by the contract.
- **Haiku** isn't used. The contract is too detailed for it to follow reliably.

**Prompt to paste** (change the path and number):

```
You are building module 03 of the Backslash Zero project in D:\Claude\project1.
Read README.md, CONTRACT.md and integrity/README.md (in that order), then build the module.
Only create or edit files your README says you own. Follow CONTRACT.md exactly; if you must deviate,
write it in CONTRACT-CHANGES.md. When finished, fill in the "Status" section of your README.
```

## 2. Order of work

1. **Wave 1, all in parallel:** 01, 02, 03, 04, 05, 07, 08, 09, 12 (+ 11 if you're doing AI).
   - 03 delivers `shared/merkle.py` first, because 04 needs it.
   - 06 can start at the same time, using the JS API in `webcrypto/README.md`.
2. **Wave 2:** when 01 and 03 say "done", start **10 (integration)**. It wires everything, runs the end-to-end tests and the chaos drills, and fixes mismatches.
3. **Rehearse:** run the demo script in `tests/README.md` 5–10 times end to end.

**Running many sessions at once:**
- Each session only touches its own folder.
- Only module 10 runs the full system. The others test their part alone, using stubs or mock data.
- Ports: module 01 tests on 8000, module 04 on 9001–9003, and everyone else uses in-process tests or mocks.

## 3. The 8-hour problem (read this before the event)

The event pages say teams turn ideas into working prototypes "all within 8 hours", but **nothing says whether pre-written code is allowed. Ask the organisers.**

**If pre-built code is allowed:**
- Build everything before 16 Dec.
- Use the event day for polish, the AI module (11), and rehearsals.

**If it isn't allowed:**
- Bring only this planning folder (docs are almost always allowed). Each teammate drives 2–3 Claude sessions in parallel.

| Event hour | Plan |
|---|---|
| 0:00–0:30 | Setup: Python 3.12, `pip install -r requirements.txt`, one hotspot, one Claude session per module |
| 0:30–4:30 | Wave 1 modules in parallel |
| 4:30–6:00 | Module 10 integrates and fixes; first full demo run |
| 6:00–7:00 | Demo rehearsals ×3, record a backup video |
| 7:00–8:00 | Pitch prep (module 12), final run, submit |

**What to drop if time runs short** (cut from the top first):
1. Share links
2. Phone host
3. AI learned availability (keep only the plain-language parser)
4. Receipts in the UI
5. Ledger UI (keep the earnings counter)

## 4. How to run (once modules exist)

```powershell
cd D:\Claude\project1
pip install -r requirements.txt
python run.py                 # coordinator + 6 simulated hosts on this laptop
python run.py --lan           # coordinator only; prints the command teammates run on their laptops
python run.py --reset         # wipe data/ for a fresh demo
```

- **Web app:** `http://<coordinator-ip>:8000/`
- **Dashboard:** `http://<coordinator-ip>:8000/dashboard/`

## 5. Folder map

```
project1/
  README.md  CONTRACT.md  SCOPE.md  comparison.html  CONTRACT-CHANGES.md (created when needed)
  requirements.txt  config.json  run.py          ← created by 01 / 09
  coordinator/      01  FastAPI app, DB, routes, SSE, clock loop
  placement/        02  schedules, coverage, choose 3 holders
  integrity/        03  audits, liveness, delivery, repair, receipts
  shared/           01 (config.py, clock.py) · 02 (presets.json) · 03 (merkle.py)
  provider/         04  host agent (stdlib only)
  webcrypto/        05  browser crypto + Python reference
  webapp/           06  user web app
  ledger/           07  billing + earnings
  dashboard/        08  live dashboard
  launcher/         09  process launcher, LAN helper
  tests/            10  end-to-end tests, chaos drills, demo runbook
  ai_availability/  11  AI schedule parser + availability learner
  pitch/            12  pitch script, slides outline, Q&A
  docs/background/      earlier design docs
  data/                 runtime only (DB, staging, host storage, logs)
```
