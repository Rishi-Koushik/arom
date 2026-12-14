# Handoff: Re-purposable Storage (Hackathon Project)

> Context for the next Claude session. Covers the user's original idea, the design corrections we agreed on, the ratings we gave, and the build plan. **Nothing has been built yet.** The user stopped an early scaffold attempt and asked to keep things verbal until they decide to build.

---

## 1. The user's original idea (in their words, summarized)

"Re-purposable storage": a three-group marketplace for cloud storage.

| Group | Role | Money flow |
|---|---|---|
| **A: Users** | Need cloud storage | Pay C |
| **B: Providers** | Have spare disk space on their machines | Get paid by C (a small amount) |
| **C: Us (admins/platform)** | Run the network | Keep the margin |

- A and B are **strangers** to each other (e.g., 3 people in each group, all unknown to each other).
- A's files are **compressed, encrypted and stored on B's machines**, at **multiple locations** for redundancy.
- Original idea: if B tries to open or tamper with the files, the files **auto-delete** from B. (See the correction below.)
- **Revenue:** (1) a cut of A's payments, (2) ad revenue.

## 2. User's direction / preferences

- **Grow it step by step:** start with a small local "playground", win a hackathon, then think about large scale.
- **Verbal first:** the user interrupted a build attempt. **Don't write code until they explicitly ask.**
- Wants honest, numeric (1–10) assessments, not hype.

---

## 3. Corrections and improvements already given to the user

### 3.1 "Auto-delete if B opens it" can't be enforced. Replace it.
B owns the hardware and can copy the folder, boot another OS or read the raw disk. Client software can't reliably stop that. Replace the claim with:

1. **Client-side encryption.** Files are encrypted on A's device before upload (AES-256-GCM; the key never leaves A). B only ever holds ciphertext, so opening it shows garbage.
2. **Erasure coding (Reed-Solomon) instead of full copies.** Split each file into *n* shards where any *k* can rebuild it (e.g., 10 shards with 6 needed, or 5 shards with 3 needed for the playground). No provider holds a whole file, and it uses less space than 3× replication.
3. **Proof-of-storage challenges.** C periodically asks B for `hash(nonce + shard)`. If B fails (data deleted or tampered with), B stops getting paid and C **rebuilds the shard on another provider**. This is the honest version of "tampering gets punished".

### 3.2 Pipeline order
```
A's file → compress → encrypt (key stays with A)
        → erasure-code into n shards → spread across B providers
        → C tracks shard map + runs periodic storage checks + repair
```
Compress **before** encrypting, because encrypted data doesn't compress.

### 3.3 Revenue feedback
- Cut of A's payments: solid.
- Ads on a *paid* storage product: weak. Alternatives:
  - A free tier with ads, paid tiers without
  - Providers paid more for better uptime, with C keeping the spread
  - Business tier for cold backups, cheaper than S3
  - Early stage: pay providers in **storage credits** instead of cash to protect margins

### 3.4 Pricing model (user decision): pay per GB
**Decision:** charge A **per GB actually stored per month** instead of fixed plans like Google's. The aim is to undercut Google, especially for **large-scale consumers** (multi-TB users, small businesses, backups).

**Why pay per GB beats Google's fixed plans:**
- Google sells fixed plans (approx. India Google One prices: 100 GB ≈ ₹130/mo, 2 TB ≈ ₹650/mo; **verify current prices before the pitch**). If you need 1.2 TB, you pay for 2 TB.
- With per-GB pricing, you pay only for what you use and costs grow smoothly with no jumps between plans.
- Volume discounts make us cheapest exactly where the big users are.

**Cost per GB to us (rough estimates; adjust later):**
| Item | Estimate |
|---|---|
| Payout to B per raw GB-month | ~₹0.08 |
| Erasure-coding overhead (5 shards, 3 needed = 1.67×) | ~₹0.13 per user-GB |
| Coordinator servers, repair bandwidth, payments | ~₹0.02 per user-GB |
| **Total cost per user-GB-month** | **~₹0.15** |

**Proposed volume tiers (draft numbers):**
| Monthly usage band | Price per GB-month |
|---|---|
| First 100 GB | ₹0.30 |
| 100 GB – 1 TB | ₹0.25 |
| 1 TB – 10 TB | ₹0.20 |
| 10 TB+ | ₹0.16 (enterprise/negotiated) |

**Comparisons for the pitch (using the draft tiers and approximate Google prices):**
| User stores | Google One | Us |
|---|---|---|
| 1.2 TB | ₹650 (must buy 2 TB plan) | ₹30 + ₹225 + ₹40 = **₹295** |
| 2 TB | ₹650 | ₹30 + ₹225 + ₹200 = **₹455** |
| 10 TB | multiple plans / Workspace, much more | ₹30 + ₹225 + ₹1,800 = **₹2,055** |

**Billing details:**
- Bill on **average GB stored over the month**, measured after compression. A pays for the compressed size, which is a selling point for compressible data like documents.
- Downloads: free up to a fair-use limit (e.g., 1× stored size/month), then a small per-GB fee. B's home upload bandwidth is the real constraint.
- Free tier (e.g., 5–10 GB) to get users in; it can carry ads if ads stay in the pitch.
- Provider payout per GB is also the lever for margin. Uptime-based payouts (better uptime = higher rate) keep providers reliable.

**Risk to flag:** the ₹0.15/GB cost depends on how little providers will accept. If providers want more, margins vanish. Test this with real people during the playground/hackathon phase.

### 3.5 Prior art (the user knows about this)
Storj, Sia, Filecoin and Tahoe-LAFS do essentially this model. Space Monkey tried a consumer version and shut down, mostly because providers went offline. The concept is validated, so the project needs a **niche angle** rather than claiming novelty.

---

## 4. Ratings given (1–10)

| Dimension | Score | Reason |
|---|---|---|
| Hackathon fit | 8 | Easy to explain, strong live demo |
| Originality | 4 | Storj/Sia/Filecoin exist, so it needs a niche |
| Feasibility (playground) | 8 | Known techniques with existing libraries; a weekend build |
| Feasibility (real scale) | 5 | Provider churn, repair bandwidth, slow home uplinks |
| Business viability | 3 | Thin margins vs. Google Drive/S3; ads don't fit |
| Trust / adoption | 4 | "Files on strangers' PCs" scares users; providers worry about storing illegal content |
| Learning value | 9 | Crypto, distributed systems, networking, payments, fault tolerance |

**Overall: ~7/10 as a hackathon project, ~3–4/10 as a startup in its current form.**

### Candidate niches (user hasn't picked one)
- **Campus/office pool:** students or idle lab PCs on the same LAN. Fast, local and trusted, and easy to demo with 3 laptops.
- **India-first micro-payouts:** providers earn small amounts over UPI for spare space ("earn from your empty 500 GB").
- **Cold backup / archive only:** compete on price, not speed.
- **Data residency:** "your data never leaves India" for regulated orgs.

---

## 5. Phased plan

### Phase 0: Playground (single laptop, next step when the user says "build")
Everything runs locally; providers are separate processes on different ports, each with its own folder.

- **Coordinator (C):** HTTP server on port 8000.
  - Receives already-encrypted blobs from the browser and erasure-codes them (e.g., k=3, n=5).
  - Distributes shards to providers and keeps the shard map in SQLite.
  - At upload time, precomputes ~20 challenges per shard (`nonce`, expected `sha256(nonce + shard)`), because C doesn't keep the shard itself.
  - Background loop (~every 15 s): challenges a random shard. On failure it marks the shard lost, reconstructs it from the surviving shards and places it on a provider that holds no shard of that file.
  - Ledger with fake money: A is charged per GB-month using the tiered pricing in §3.4 (show a live "your bill vs. Google" comparison in the UI); B earns credits per GB stored, paid only when challenges pass.
  - Download: fetch any k shards, decode, return the ciphertext to the browser.
- **Providers (B):** ~6 small HTTP servers (ports 9001–9006), each storing shards in `./providers/pN/`.
  - Endpoints: store shard, get shard, answer challenge, plus demo endpoints `/tamper` (corrupts a random shard) and offline/online toggle.
- **Web UI for A** (served by the coordinator):
  - Compression via `CompressionStream('gzip')` and encryption via Web Crypto AES-GCM with a password-derived key (PBKDF2). **The coordinator never sees plaintext or the key.**
  - Upload, list and download files; provider health dashboard; ledger view.
  - Download decrypts in the browser.
- **Launcher:** one script (`run.py`) spawns the coordinator and all providers.
- **Demo script for judges:**
  1. Upload a file.
  2. Open a shard on a provider: it's gibberish.
  3. Kill 2 of the providers holding shards: the file still downloads.
  4. Tamper with a shard: the challenge fails, the provider is penalized and the shard is auto-repaired elsewhere.

### Phase 1: Multi-device LAN (hackathon version)
Providers run on 3–6 real laptops on the same Wi-Fi; the coordinator runs on one machine. Same code, with the coordinator address made configurable.

### Phase 2: Post-hackathon
Real auth, a provider desktop agent, uptime-weighted placement, payouts (credits, then UPI), NAT traversal, a chosen niche, legal/ToS for providers.

---

## 6. Suggested tech stack (not final; confirm with the user)
- **Backend:** Python + FastAPI + uvicorn (or Node). SQLite for the shard map and ledger.
- **Erasure coding:** a `zfec`/`reedsolo`-style library, or a small numpy GF(256) Vandermonde implementation if Windows build issues appear (`zfec` may need a compiler).
- **Crypto:** Web Crypto in the browser (AES-GCM + PBKDF2). Python `cryptography` if any server-side crypto is needed.
- **HTTP client between services:** `httpx`.

## 7. Environment notes (user's machine)
- Windows 11, working directory `D:\Claude`. Shells: PowerShell (primary) and Git Bash.
- Python **3.12.10** installed.
- **`fastapi` is NOT installed** (the import failed). Check `numpy`, `uvicorn` and `httpx` too before building; install with `pip install fastapi uvicorn httpx numpy`.
- No project folder exists yet. Suggested location: `D:\Claude\<project-name>\` (name not chosen).

## 8. Open questions for the user
1. Project name?
2. Which niche/angle (campus, UPI micro-payouts, cold backup, data residency)?
3. Python or Node for the backend?
4. Which hackathon / deadline / team size? (Affects scope.)
5. Keep ads in the pitch, or switch to free-tier/credits?
6. Confirm the pricing tier numbers and provider payout rate (§3.4 values are drafts).
