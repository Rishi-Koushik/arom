# Re-purposable Storage: benchmark against 63 hackathon winners, plus the final design (v2)

> Written 2026-12-01 as a companion to `repurposable-storage-handoff.md`. All scores are **my estimates from public write-ups** (Devpost pages, Filecoin/ETHGlobal blogs, Stanford Daily, Microsoft and Google posts). They are not official judging scores. **v2 is a proposal; nothing is built yet.**

---

## 1. Verdict

| | Average /10 | Rank (of 65) | Beats |
|---|---|---|---|
| **v1: handoff design** | **6.1** | 55 | 10 of 63 winners |
| **v2: improved design (§8)** | **7.3** | 32 | 32 of 63 winners, including every storage-category winner (the best of them, Shard, scores 7.2) |
| Average of all 63 winners | 7.1 | | |
| Average of the 15 overall winners / world champions | 8.0 | | |

- **v1** has strong engineering but weak problem urgency and novelty. Its core idea already won a sponsor prize as *nfinite.space* at Hack the North 2016: spare PC disk space, with files chunked, replicated and spread over peers.
- **v2** realistically targets a **track or sponsor prize (likely)**, then **top-3 overall (possible with a flawless live demo)**. A **grand prize is unlikely**: 12 of the 15 overall winners solve health, disability or safety problems.

## 2. Method

- **63 winners from 2016–2026:** TreeHacks 2025/2026, Cal Hacks 11.0/12.0, Hack the North 2016/2024/2025, HackFS 2020, Hack FEVM 2022, FVM Dataverse Hack, HenHacks 2025, RevolutionUC 2026, Web3 Infinity 2022, Cosmos HackAtom VI, WyoHackathon 2019, ETHIndia 2024, Smart India Hackathon 2024, Microsoft Imagine Cup 2021–2025 and Google Solution Challenge 2023–2024.
- **Criteria (1–10):**
  - **PR**, problem relevance: how urgent and widespread the problem is.
  - **TE**, technical execution: depth and completeness of what was built.
  - **IN**, innovation: novelty against existing solutions.
  - **FI**, feasibility/impact: realistic adoption path × size of impact.
  - **PS**, presentation.
- **Presentation for winners** is inferred from placement: overall or grand prize ≈ 9, finalist 8–9, track prize 7–8, pool prize 6. Yours is assumed above average (v1 7.5, v2 8, because v2 adds a physical failure demo).
- **Groups:**
  - **Storage:** 20 direct comparables.
  - **Big hackathon:** 24 projects.
  - **Global competition:** 10 projects. These run for months, so the bar is higher.
  - **India:** 6 projects.
  - **Web3 infra:** 3 projects.
- **Data gaps:** Devpost and ETHGlobal blocked automated fetches; I read Devpost through a browser instead. The ETHGlobal showcase sits behind a bot check, which I did not bypass, so no HackFS 2021–2024 finalists are included.

## 3. Ranked table

| # | Project | Event · prize | What it is | Type | PR | TE | IN | FI | PS | Avg |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Argus | Imagine Cup 2025 · World Champion | AI wearable guide for low vision | Global comp. | 9 | 9 | 7 | 9 | 9 | 8.6 |
| 2 | Shepherd | TreeHacks 2026 · Grand Prize | Motorized CV smart cane that steers the blind | Big hackathon | 9 | 9 | 8 | 7 | 9 | 8.4 |
| 3 | FROM YOUR EYES | Imagine Cup 2024 · World Champion | Image/video descriptions for the blind + B2B API | Global comp. | 9 | 8 | 7 | 9 | 9 | 8.4 |
| 4 | PUSHPA | TreeHacks 2025 · Edge AI prize | Smart glasses steer drones for wildfire patrol | Big hackathon | 9 | 9 | 9 | 6 | 8 | 8.2 |
| 5 | BrailleBot | TreeHacks 2025 · Best Hardware | Braille printer for under $15 | Big hackathon | 9 | 8 | 8 | 8 | 8 | 8.2 |
| 6 | HawkWatch | TreeHacks 2025 · Grand Prize 1st | VLM turns any camera into a threat-alert system | Big hackathon | 9 | 8 | 7 | 8 | 9 | 8.2 |
| 7 | V Bionic (ExoHeal) | Imagine Cup 2022 · World Champion | Portable hand-rehab exoskeleton + app | Global comp. | 9 | 8 | 7 | 8 | 9 | 8.2 |
| 8 | Wonder Reader | Solution Challenge 2023 · Top 3 | 3D-printed digital braille reader | Global comp. | 9 | 8 | 7 | 8 | 9 | 8.2 |
| 9 | REWEBA | Imagine Cup 2021 · World Champion | IoT infant screening for rural clinics | Global comp. | 10 | 7 | 7 | 8 | 9 | 8.2 |
| 10 | Alerta | Smart India Hackathon 2024 · Winner | AI translation to/from Indian Sign Language | India | 9 | 8 | 7 | 8 | 8 | 8.0 |
| 11 | BuzzBusters | Solution Challenge 2023 · Top 3 | Early warning for mosquito-borne epidemics | Global comp. | 9 | 8 | 8 | 7 | 8 | 8.0 |
| 12 | FaceTimeOS | Cal Hacks 12.0 (2025) · 1st Overall | FaceTime your Mac; AI agents operate it | Big hackathon | 7 | 8 | 9 | 7 | 9 | 8.0 |
| 13 | Haven | Cal Hacks 12.0 · YC 1st + Fetch.ai | Agentic hospital command center | Big hackathon | 9 | 8 | 7 | 8 | 8 | 8.0 |
| 14 | Edith | TreeHacks 2025 · Most Technically Complex | AI 'second pair of eyes' for accessibility | Big hackathon | 8 | 9 | 7 | 7 | 8 | 7.8 |
| 15 | Duet | Cal Hacks 11.0 (2024) · 1st Overall | EEG brainwaves -> adaptive music therapy | Big hackathon | 7 | 8 | 9 | 6 | 9 | 7.8 |
| 16 | Hearti | TreeHacks 2025 · Most Impactful | CV/VLM congenital-heart-disease diagnosis aid | Big hackathon | 9 | 8 | 7 | 7 | 8 | 7.8 |
| 17 | HexaSAR | Smart India Hackathon 2024 · Winner | SAR-image change detection on Earth Engine | India | 8 | 8 | 7 | 8 | 8 | 7.8 |
| 18 | Portable Braille | TreeHacks 2025 · Grand Prize 3rd | Braille-learning device for blind youth | Big hackathon | 9 | 8 | 6 | 8 | 8 | 7.8 |
| 19 | PulseGrip | Hack the North 2024 · Finalist | EMG-driven hand-closing aid for paralysis | Big hackathon | 9 | 8 | 7 | 7 | 8 | 7.8 |
| 20 | ROSS | Hack the North 2025 · Finalist | Art for the blind via touch, heat, sound | Big hackathon | 8 | 8 | 9 | 6 | 8 | 7.8 |
| 21 | Ted.AI | Cal Hacks 12.0 · 2nd Overall | Emotion-sensing AI companion for kids' wellness | Big hackathon | 8 | 8 | 8 | 6 | 9 | 7.8 |
| 22 | Hardware Context Protocol | Cal Hacks 12.0 · Best Hardware | MCP for hardware; LLM drives robots | Big hackathon | 6 | 9 | 9 | 6 | 8 | 7.6 |
| 23 | ATTI | Solution Challenge 2024 · Winner | Dementia support app | Global comp. | 9 | 7 | 7 | 7 | 8 | 7.6 |
| 24 | Alpha-Eye | Solution Challenge 2024 · Winner | Vision-impairment assistance app | Global comp. | 9 | 7 | 6 | 8 | 8 | 7.6 |
| 25 | HeadHome | Solution Challenge 2023 · Top 3 | Dementia-wandering safety app | Global comp. | 9 | 7 | 6 | 8 | 8 | 7.6 |
| 26 | Project No Cap | Cal Hacks 12.0 · 3rd Overall | Real-time AI misinformation verification | Big hackathon | 9 | 7 | 6 | 7 | 9 | 7.6 |
| 27 | Expungo | Cal Hacks 12.0 · Greatest Social Impact | Makes criminal-record expungement simple | Big hackathon | 9 | 6 | 7 | 8 | 8 | 7.6 |
| 28 | DUM-E | Hack the North 2025 · Finalist | Voice-driven robotic arm with CV | Big hackathon | 6 | 9 | 7 | 6 | 9 | 7.4 |
| 29 | Lattice | Hack the North 2025 · Finalist | Holographic communication | Big hackathon | 6 | 9 | 8 | 5 | 9 | 7.4 |
| 30 | Evibe | Smart India Hackathon 2024 · Winner | Dynamic wireless EV charging on the move | India | 8 | 8 | 8 | 5 | 8 | 7.4 |
| 31 | PrivInsure | ETHIndia 2024 · PSE 1st | 2-party-computation insurance eligibility | India | 8 | 8 | 8 | 6 | 7 | 7.4 |
| 32 | **OURS v2 (improved, below)** | - | Campus/India re-purposed-device backup cloud (borrowed parts) | OURS | 7.5 | 8.5 | 6 | 6.5 | 8 | **7.3** |
| 33 | OmNom | TreeHacks 2025 · Most Creative | Autonomous late-night food-delivery robot | Big hackathon | 5 | 9 | 9 | 4 | 9 | 7.2 |
| 34 | ChessMate | Hack the North 2025 · Finalist | Motorized chessboard with coaching + voice | Big hackathon | 6 | 8 | 7 | 6 | 9 | 7.2 |
| 35 | Shard | Cal Hacks 12.0 (2025) · Best Use of Sui | Idle Macs as paid compute; encrypted fragments, USDC per task | Storage | 7 | 8 | 7 | 6 | 8 | 7.2 |
| 36 | Krates | Cal Hacks 12.0 · YC 1st | AI DevOps for Docker/Kubernetes | Big hackathon | 7 | 7 | 6 | 8 | 8 | 7.2 |
| 37 | Sauron | Hack the North 2025 · Finalist | Speeds up police work on cold cases | Big hackathon | 8 | 7 | 7 | 6 | 8 | 7.2 |
| 38 | Spoon Share | Solution Challenge 2024 · Winner | Food-waste sharing app (India) | Global comp. | 8 | 6 | 6 | 8 | 8 | 7.2 |
| 39 | HiveMind | TreeHacks 2025 · Education Grand Prize | AI 'second brain' for learning | Big hackathon | 7 | 7 | 6 | 7 | 8 | 7.0 |
| 40 | Valist | HackFS 2020 · Finalist | Decentralized software publishing + notarization | Storage | 7 | 7 | 7 | 7 | 7 | 7.0 |
| 41 | Based Pulse | ETHIndia 2024 · PSE 2nd | Anonymous civic incident reporting | India | 8 | 7 | 6 | 6 | 7 | 6.8 |
| 42 | ByteScatter | HenHacks 2025 · Cybersecurity | Encrypts + splits files across Drive/Dropbox/OneDrive | Storage | 7 | 7 | 6 | 7 | 7 | 6.8 |
| 43 | HackOverflow | TreeHacks 2026 · Fetch.ai prize | Stack Overflow for AI agents | Big hackathon | 6 | 7 | 8 | 6 | 7 | 6.8 |
| 44 | Library of Mestionora | RevolutionUC 2026 · 3rd Overall | I2P backup swarm; health checks + self-healing replication | Storage | 7 | 7 | 7 | 5 | 8 | 6.8 |
| 45 | TollChain | ETHIndia 2024 · 3 prizes | Private on-chain FASTag tolling | India | 7 | 7 | 7 | 5 | 8 | 6.8 |
| 46 | IPFS Recovery | HackFS 2020 · Finalist | Reed-Solomon + alpha-entanglement erasure codes for IPFS | Storage | 6 | 8 | 8 | 5 | 6 | 6.6 |
| 47 | Decentralized Docker Hub | HackFS 2020 · Finalist | Docker images on IPFS (hot) + Filecoin (cold) | Storage | 6 | 7 | 6 | 6 | 7 | 6.4 |
| 48 | Koios | Hack FEVM 2022 · Filecoin runner-up | No-code data DAO platform | Web3 infra | 6 | 7 | 7 | 5 | 7 | 6.4 |
| 49 | BlockSig | HackFS 2020 · Finalist | Notarized e-signing; encrypted docs on IPFS | Storage | 7 | 6 | 6 | 6 | 7 | 6.4 |
| 50 | Sovereign Keep | WyoHackathon 2019 · Best for Wyoming ($15.75k) | Jurisdiction-shielded storage of keys/data | Storage | 6 | 5 | 7 | 6 | 8 | 6.4 |
| 51 | Sailplane | HackFS 2020 · Finalist | Peer-to-peer Dropbox on IPFS + OrbitDB | Storage | 6 | 7 | 6 | 5 | 7 | 6.2 |
| 52 | WalTer | ETHIndia 2024 · Walrus 1st | Dev toolkit + database on Walrus storage | Storage | 5 | 7 | 6 | 6 | 7 | 6.2 |
| 53 | DMedico | FVM Dataverse Hack · Spheron 1st | Patient-controlled medical files on FVM/IPFS | Storage | 8 | 6 | 5 | 5 | 7 | 6.2 |
| 54 | PlanetFlare | HackFS 2020 · Finalist | Open CDN market: anyone serves files and gets paid | Storage | 6 | 6 | 7 | 5 | 7 | 6.2 |
| 55 | **OURS v1 (handoff design)** | - | Spare-disk marketplace: encrypt, erasure-code, audit, repair | OURS | 6 | 8 | 4 | 5 | 7.5 | **6.1** |
| 56 | Soulmates | Hack FEVM 2022 · Filecoin Grand Prize | Soulbound-token issuance engine | Web3 infra | 5 | 7 | 6 | 5 | 7 | 6.0 |
| 57 | PAN Protocol | HackFS 2020 · Finalist | Open web annotations on IPFS + Ethereum | Web3 infra | 6 | 6 | 6 | 5 | 7 | 6.0 |
| 58 | PODP | Hack FEVM 2022 · Data DAO prize | Soulbound token proves you preserve data | Storage | 6 | 6 | 7 | 5 | 6 | 6.0 |
| 59 | Storz | Web3 Infinity 2022 · Storage track + Community Choice | AES-256 encrypted file storage/sharing on IPFS | Storage | 6 | 6 | 4 | 6 | 8 | 6.0 |
| 60 | nfinite.space | Hack the North 2016 · AWS prize | Unused PC disk space as a cloud; server chunks + replicates | Storage | 6 | 6 | 6 | 4 | 7 | 5.8 |
| 61 | poLateral | Hack FEVM 2022 · Filecoin DeFi | Lends FIL collateral to storage providers | Storage | 6 | 6 | 6 | 5 | 6 | 5.8 |
| 62 | Nym Eternity Service 2.0 | Cosmos HackAtom VI · NYM 2nd | Client-encrypted files via mixnet to storage nodes | Storage | 5 | 7 | 6 | 4 | 6 | 5.6 |
| 63 | FAFU | Hack FEVM 2022 · Pool prize | DAO/multisig file storage on Filecoin | Storage | 5 | 6 | 5 | 5 | 6 | 5.4 |
| 64 | Walrus-SDK | ETHIndia 2024 · Walrus hon. mention | TS SDK to upload/retrieve/encrypt on Walrus | Storage | 5 | 6 | 4 | 6 | 6 | 5.4 |
| 65 | Deal-Lock | Hack FEVM 2022 · Pool prize | Time-locked Filecoin storage deals | Storage | 4 | 5 | 5 | 4 | 6 | 4.8 |

## 4. Averages by group

| Group | n | PR | TE | IN | FI | PS | Avg |
|---|---|---|---|---|---|---|---|
| Overall winners / champions / top-3 | 15 | 8.6 | 7.9 | 7.3 | 7.4 | 8.7 | **8.0** |
| Global competitions | 10 | 9.0 | 7.5 | 6.8 | 8.0 | 8.5 | 8.0 |
| Big-hackathon winners | 24 | 7.7 | 8.0 | 7.5 | 6.7 | 8.4 | 7.7 |
| India winners | 6 | 8.0 | 7.7 | 7.2 | 6.3 | 7.7 | 7.4 |
| All 63 winners | 63 | 7.3 | 7.3 | 6.9 | 6.4 | 7.8 | **7.1** |
| Storage winners | 20 | 6.0 | 6.5 | 6.0 | 5.4 | 6.8 | 6.2 |
| **Ours v1** | | 6 | 8 | 4 | 5 | 7.5 | **6.1** |
| **Ours v2** | | 7.5 | 8.5 | 6 | 6.5 | 8 | **7.3** |

## 5. What the winners show

1. **Overall winners are 12/15 health, disability or safety projects with a live or physical demo.** Their two highest criteria are problem relevance (8.6) and presentation (8.7). This is the gap we must close.
2. **Storage projects usually win track or sponsor prizes:**
   - nfinite.space: AWS prize, Hack the North 2016
   - Shard: Sui prize, Cal Hacks 12.0
   - ByteScatter: Cybersecurity, HenHacks 2025
   - Storz: Storage track, Web3 Infinity 2022
   - WalTer: Walrus prize, ETHIndia 2024

   The one storage project that placed overall, Library of Mestionora (3rd at RevolutionUC 2026), sold a sharp threat model ("no government can burn this library") plus visible self-healing.
3. **Judges have seen the mechanism before.** nfinite.space (spare disks + chunks), ByteScatter (encrypt + scatter) and IPFS Recovery (erasure coding) all won. Novelty has to come from *who it's for* and *what it survives*.
4. **Our technical depth is already above the winner average** (8 vs 7.3). Extra engineering for its own sake won't move the score; the story and the demo will.

## 6. Borrowed parts

| # | Part added to our design | Borrowed from | What it fixes |
|---|---|---|---|
| 1 | **Merkle-proof audits.** C keeps one 32-byte root per shard and asks for a random 1 KiB leaf plus its Merkle path. | Sia storage proofs | Unlimited audits. Replaces the "20 precomputed challenges" and C never needs the shard. |
| 2 | **File health bar.** Repair starts when redundancy drops below a threshold, and every host reserves a little "emergency" space for repairs. | Library of Mestionora (RevolutionUC 2026, 3rd); IPFS Recovery (HackFS 2020) | Self-healing you can see. Repairs never fail for lack of space. |
| 3 | **Peer reputation with penalties** for failed or lying audits. | Library of Mestionora | Flaky or dishonest hosts lose placement. |
| 4 | **Vetting of new hosts + held-back earnings.** Escrow is returned on graceful exit and forfeited if the host vanishes. | Storj | Provider churn, the biggest scale risk in the handoff. |
| 5 | **Key hierarchy:** password → master key → per-file keys. Optional cloud-folder "hosts". | ByteScatter (HenHacks 2025) | Sharing one file never exposes the others. The network can start before many peers exist. |
| 6 | **One-click host app with a live earnings ticker.** Failed work is re-queued automatically. | Shard (Cal Hacks 12.0) | Host onboarding and motivation. |
| 7 | **Hot and cold tiers.** | Decentralized Docker Hub (HackFS 2020) | Recent files are fast; the archive is cheap. |
| 8 | **Time-locked, versioned backups:** deletes wait out a lock period. | Deal-Lock (Hack FEVM 2022) | Ransomware or a stolen password can't wipe the backups. |
| 9 | **Signed storage receipt** and a "prove my file is alive" button. | PODP (Hack FEVM 2022); Walrus availability certificates | Verifiable trust without a blockchain, and a strong demo moment. |
| 10 | **Share links with the key in the URL `#fragment`**, plus public and private files. | Storz (Web3 Infinity 2022); Firefox Send pattern | Sharing while the server never sees keys. |
| 11 | **Hosts set an ask price**, and placement weighs price × reliability. | PlanetFlare (HackFS 2020) | Market-driven payouts and margin control. |
| 12 | **"Data never leaves campus / India" as a feature.** | Sovereign Keep (WyoHackathon 2019) | Gives institutions a real reason to buy. |
| 13 | **Retired phones as storage nodes.** | Phone re-use research (UCSD "junkyard computing", University of Tartu) | Makes the name literal, opens the sustainability/e-waste track, and is a wow moment. |
| 14 | **A physical failure on stage, a human story and impact counters.** | Shepherd, HawkWatch, BrailleBot, PulseGrip | Presentation and problem relevance. |

## 7. Your rating: v1 vs v2

| Criterion | v1 | v2 | Why it moved |
|---|---|---|---|
| Problem relevance | 6 | 7.5 | v1 pitched "cheaper storage", but Google is cheap and trusted. v2 pitches "backups that survive disk death, theft and ransomware, on hardware you already own, kept on campus". |
| Technical execution | 8 | 8.5 | Adds Merkle proofs, reputation and escrow, time-locks, receipts and a phone node. |
| Innovation | 4 | 6 | The mechanism is prior art (nfinite.space, Storj, Sia). The campus + ransomware + e-waste combination is new for a student hackathon. |
| Feasibility / impact | 5 | 6.5 | A campus pilot gets LAN speed, trusted hosts, and credits instead of cash. Vetting and escrow handle churn. |
| Presentation (assumed above average) | 7.5 | 8 | Unplug a laptop and airplane-mode a phone live; the network heals on screen. |
| **Average** | **6.1** | **7.3** | |

**Upside:** a sharper human story, such as a clinic or college that lost data to ransomware, could push problem relevance to about 8 and the average to about 7.4–7.5.

---

## 8. Final project implementation (v2)

### 8.1 Pitch and niche
- **One-liner:** "Your campus already owns a cloud. It's sitting idle in lab PCs, laptops and drawer phones. Re-purposable Storage turns that idle space into an encrypted, self-healing, ransomware-proof backup cloud that never leaves campus, and pays the people who host it."
- **Niche (recommended; your call):**
  1. **Campus pool first:** department backups, project archives and research datasets. It runs at LAN speed, hosts are trusted members of an institution (which removes the "strangers" fear) and payment can be credits.
  2. **Then clinics and MSMEs** that want data kept in India.
  3. **Then public hosts with UPI micro-payouts.**
- **Roles (same as the handoff):**
  - **A**, users: browser.
  - **B**, hosts: laptop, lab PC, Android phone, or a cloud folder (stretch).
  - **C**, coordinator.

### 8.2 Architecture
```
 [Browser: user A]                    [Coordinator C :8000]                     [Hosts B :9001..]
 gzip → AES-GCM (per-file key) ─────▶ RS(k=3,n=5) → Merkle roots → placement ──▶ laptop / lab PC / phone
 decrypt ◀──── fastest-3 shards ────  audits · repair · ledger · receipts ◀────── Merkle proofs, heartbeats
                                      SSE events ─────▶ [Network dashboard]
```

### 8.3 Pipeline
1. **Browser:**
   - Compress the file with `CompressionStream('gzip')`.
   - Encrypt it in 1 MiB chunks with AES-256-GCM. Each chunk gets a random 12-byte nonce, and the chunk index goes in the AAD so chunks can't be reordered.
   - Derive the file key as `HKDF(master, file_id)`. The master key is `PBKDF2-SHA256(password, salt, 600k iterations)`.
   - Encrypt the file name too.
   - Upload the ciphertext. Keys never leave the browser.
2. **Coordinator:**
   - Erasure-code the ciphertext: Reed-Solomon, k=3, n=5, giving 1.67× overhead and surviving any 2 lost shards.
   - Compute a Merkle root per shard (1 KiB leaves, SHA-256).
   - Place the 5 shards on 5 hosts on different `site`s.
   - Return a signed receipt.
3. **Background:**
   - Audit random shards every ~10 s. Each file gets a health score.
   - When health drops below the threshold, rebuild the missing shard on a new host.
4. **Ledger:**
   - A is billed per GB-month of average compressed storage, using the handoff's tiers.
   - B earns per GB-hour, but only for hours with passing audits.
   - Part of a new host's pay is held in escrow.

### 8.4 Components
| Component | Tech | Notes |
|---|---|---|
| Coordinator (C) | Python 3.12, FastAPI + uvicorn, httpx, numpy, SQLite | Files, hosts, audits, repair, ledger, receipts, SSE stream |
| Host agent (B) | **One stdlib-only Python file** (`http.server`, `hashlib`, `json`) | Zero installs, so it runs on Windows/macOS/Linux **and Android via Termux** |
| Web app (A) | Plain HTML/JS, Web Crypto, no build step | Upload/download, file list, share links, receipt check, time-lock, bill |
| Network dashboard | HTML + local copy of a graph library (no CDN) | Live node graph, audit feed, health bars, repair animation, impact counters |
| Launcher `run.py` | Python | Spawns C + N local hosts. `--lan` mode for real laptops; prints a QR code for phones to join |

Folder layout:
```
<project>/run.py
<project>/coordinator/{app.py, rs.py, merkle.py, placement.py, ledger.py, db.py}
<project>/host/host.py
<project>/web/{index.html, app.js, crypto.js, dashboard.html, dashboard.js}
<project>/data/{coordinator.db, hosts/h1..h6/}
```

### 8.5 Core algorithms and parameters
- **Erasure coding:**
  - Systematic Cauchy Reed-Solomon over GF(256), implemented with numpy log/antilog tables (~120 lines).
  - Use `zfec` instead only if a Windows wheel installs cleanly.
- **Merkle audits (from Sia):**
  - C stores `root` and `leaf_count` per shard.
  - Challenge: `(shard_id, random leaf i, nonce)`. The host returns the leaf plus its sibling path within a 2-second deadline. C verifies in O(log n).
  - Nothing is precomputed, so audits are unlimited.
- **Placement:**
  - Candidates are hosts that are online, have free space, hold no shard of this file, and are on distinct sites where possible.
  - Each candidate's weight is `reputation × (1/ask_price) × free_space_factor`, and the pick is a weighted random choice.
  - Hosts still in vetting get at most 1 shard per file.
- **Health and repair:**
  - `health = healthy_shards / n`.
  - **Demo mode:** repair as soon as healthy < n.
  - **Scale mode (lazy repair, Storj-style):** repair at ≤ k+1.
  - To repair, fetch the fastest k shards, decode, re-encode only the missing index, place it on a new host and verify its root.
- **Reputation:**
  - Score is an EWMA of audit pass rate and uptime.
  - 3 failures within a window → suspended. A tamper → evicted.
  - Hosts start in `vetting` until they pass 10 audits (demo scale).
- **Escrow (from Storj):**
  - 50% of a vetting host's earnings is held.
  - The escrow is released after the vetting window or on graceful exit (the host hands off its shards first).
  - It is forfeited if the host vanishes or tampers.
- **Fastest-k download:** request every available shard in parallel and decode with the first 3 that arrive.
- **Time-lock and versions (from Deal-Lock):**
  - Each upload of the same path creates a new version.
  - Versions are write-once until `lock_until`, so a delete request inside the lock is refused.
- **Receipts:**
  - Contents: ECDSA P-256 signed JSON `{file_id, cipher_sha256, k, n, shard_roots, host_ids, ts}`.
  - The browser verifies the signature with Web Crypto.
  - "Verify now" triggers fresh audits on every shard.
- **Share links:** `/s/<file_id>#<file_key>`. The fragment is never sent to the server.
- **Billing:**
  - Tiers ₹0.30 / 0.25 / 0.20 / 0.16 per GB-month, on average compressed GB.
  - Host payout per audited GB-hour.
  - Platform margin shown live.

### 8.6 Data model (SQLite)
| Table | Columns |
|---|---|
| files | id, owner, enc_name, cipher_size, cipher_sha256, k, n, tier, version_of, lock_until, created_at |
| shards | id, file_id, idx, host_id, size, merkle_root, leaf_count, status (healthy/suspect/lost/repairing), last_audit |
| hosts | id, name, url, site, kind (laptop/pc/phone/cloud), capacity, used, ask_price, reputation, state (vetting/active/suspended/exited), audits_ok, audits_fail, joined_at, last_seen |
| audits | id, shard_id, host_id, leaf, ok, latency_ms, ts |
| ledger | id, ts, party (user/host/platform), party_id, kind (charge/earn/hold/release/forfeit), paise, memo |
| receipts | file_id, body_json, signature |

### 8.7 API
- **Coordinator:**
  - `POST /api/files` (ciphertext, enc_name, tier, lock_days) → `{file_id, receipt}`
  - `GET /api/files` · `GET /api/files/{id}` (shards and health) · `GET /api/files/{id}/blob` (fastest-k)
  - `POST /api/files/{id}/verify` · `DELETE /api/files/{id}` (refused while locked)
  - `POST /api/hosts/join` · `POST /api/hosts/{id}/heartbeat` · `POST /api/hosts/{id}/exit`
  - `GET /api/ledger` · `GET /api/quote?gb=1200` (vs Google One / B2)
  - `GET /api/events` (SSE) · `POST /api/demo/{kill|revive}/{host}`
- **Host:**
  - `PUT|GET|DELETE /shards/{id}`
  - `POST /audit {shard_id, leaf, nonce}` → `{leaf_b64, path[]}`
  - `GET /status`
  - `POST /demo/{offline|online|tamper|wipe}`

### 8.8 Screens
1. **My files:** upload, health bar, tier, lock days, share, "verify my file", versions.
2. **Bill:** live tiered bill vs Google One and Backblaze B2.
3. **Host page:** space offered, shards held, audits, reputation, earnings ticker and held amount; buttons for offline, tamper and graceful exit.
4. **Network dashboard:** node graph, audit feed (green/red), repair animation, and counters for GB re-purposed, devices revived, ₹ saved and ₹ earned by hosts.

### 8.9 Honest pricing for the pitch
- **Google One India** list prices: ₹130/mo for 100 GB and ₹650/mo for 2 TB. A Dec 2025 report put the annual 2 TB plan at ₹5,399 for year one and ₹6,500 after, i.e. **≈ ₹450–540/mo**.
- **Against Google we only win at awkward sizes and multi-TB.** At 2 TB our ₹455 is roughly a tie. At 1.2 TB we charge ₹295 against Google's ₹650 (you'd have to buy the 2 TB plan).
- **Against backup storage we win clearly.** Backblaze B2 is $6.95/TB-month, about ₹0.6/GB at ₹85–90 per US$. Our ₹0.16–0.30/GB is **2–4× cheaper**. Pitch against B2/S3 for backups, not against Google.
- **Campus pilot pays in credits, not cash.** For example, host 100 GB and store 50 GB free. This avoids the margin risk in the handoff (§3.4).
- **Drop ads from the pitch.** Use the free tier plus credits instead.

### 8.10 Demo script (3 minutes; 4 laptops + 1 old Android phone on your own hotspot)
| Time | Beat |
|---|---|
| 0:00 | **Hook:** the dashboard shows "1.9 TB idle in this room". "This phone was in a drawer; now it's a storage node." |
| 0:20 | **Upload** a 15 MB "final-year project" zip. The browser compresses and encrypts it, 5 shards fly to 5 devices, and a receipt appears. |
| 0:50 | **Privacy:** open a shard on a host and show it's gibberish. The coordinator only sees encrypted names. |
| 1:05 | **Failure:** close one laptop's lid and airplane-mode the phone. The download still works. Health drops to 60%, then repair brings it back to 100% in about 15 s. |
| 1:40 | **Cheating host:** press "tamper". The next audit flashes red, reputation drops, held pay is forfeited and the shard is rebuilt elsewhere. |
| 2:05 | **Ransomware:** an "attacker" with the password tries to delete the backup. The 7-day lock blocks it, and you restore the clean version. |
| 2:25 | **Money and impact:** the bill vs Google/B2, the host earnings ticker, and GB re-purposed. |
| 2:50 | **Ask:** a campus pilot. Roadmap: UPI payouts, then clinics. |

### 8.11 Build plan (36 h, 3–4 people; for 24 h, cut the stretch items)
| Hours | Work |
|---|---|
| 0–3 | Freeze the API and DB schema. Skeleton repo. `run.py` spawns C + 6 hosts. |
| 3–10 | Upload → encode → place. Download → fastest-k decode. Browser crypto round-trip test. |
| 10–16 | Merkle audits, health score, repair loop, host status pages. |
| 16–22 | Ledger (tiers, payouts, escrow), reputation and vetting, receipts. |
| 22–28 | Dashboard, time-lock and versions, share links, phone node (spike it early, around hour 6). |
| 28–32 | **Feature freeze.** Run the demo script end to end 10 times; fix flakiness; record a backup video. |
| 32–36 | Slides: problem → live demo → prior-art slide → numbers → roadmap. Rehearse. |

**Roles:**
- **P1, core:** RS codec, Merkle trees, upload/download, placement, repair.
- **P2, hosts and infra:** host agent, launcher, LAN/hotspot setup, Termux phone, chaos switches.
- **P3, web app:** browser crypto, file list, share links, receipt checks, time-lock.
- **P4, dashboard and pitch:** SSE feed, node graph, bill widgets, counters, slides.

**Must-have:**
- browser compress + encrypt
- RS(3,5) across 6 hosts
- Merkle audits
- repair
- dashboard
- tamper and offline switches
- ledger with tiered billing and escrow
- receipts

**Stretch:**
- phone node (high payoff)
- time-locks
- share links
- hot cache
- cloud-folder host
- QR join
- UPI payout mock-up

### 8.12 Tracks to enter
This category's winners won exactly these kinds of prizes:
- cybersecurity / privacy
- sustainability / e-waste
- open innovation / infrastructure
- storage or Web3 sponsor prizes (Filecoin, Walrus, Storj). Add on-chain anchoring of receipt hashes only if such a prize is offered.

At Smart India Hackathon, look for ministry problem statements on secure or backup storage.

### 8.13 Risks and mitigations
| Risk | Mitigation |
|---|---|
| "Isn't this Storj/Sia/Filecoin?" | Show a prior-art slide. Differentiate: institution-owned, re-purposed devices, ransomware time-locks, no token, receipts. |
| Venue Wi-Fi | Bring your own router or hotspot. Everything runs offline, with no CDN assets. |
| Phone node flakes | It's never critical (n=5 across 6 hosts). Keep a backup video. |
| Large files are slow | Demo with files ≤ 20 MB. Mention chunked streaming for scale. |
| Sybil hosts (one PC posing as many) | Site tags and vetting now; device attestation or UPI-VPA KYC later. |
| Hosts fear illegal content | Hosts only ever hold ciphertext shards and can't rebuild anything alone. Add ToS and uploader accountability in Phase 2. |
| Thin margins | Pay in credits during the pilot. Uptime-weighted payouts later. |

### 8.14 Still open (your call)
1. Project name.
2. Which hackathon, the deadline and the team size.
3. Confirm the niche: campus first, as recommended.
4. Python backend (recommended; already installed) or Node.
5. Confirm the tiers and host payout rate.

---

## 9. Sources
- HackFS 2020 finalists: https://filecoin.io/blog/hackfs-finale/
- Hack FEVM 2022 finalists: https://filecoin.io/blog/announcing-the-hack-fevm-finalists
- TreeHacks 2025: https://treehacks-2025.devpost.com/project-gallery and https://stanforddaily.com/2025/02/18/treehacks-awards-200000-in-prizes-to-students-from-around-the-world/
- TreeHacks 2026: https://stanforddaily.com/2026/02/15/12th-annual-treehacks/
- Cal Hacks 12.0: https://cal-hacks-12-0.devpost.com/project-gallery
- Cal Hacks 11.0 (Duet): https://stanforddaily.com/2024/11/20/stanford-students-win-cal-hacks/ and https://www.emotiv.com/blogs/news/duet-brainwaves-music-bci-wins-calhacks-2024
- Hack the North 2024/2025: https://hackthenorth2024.devpost.com/project-gallery and https://hackthenorth2025.devpost.com/project-gallery
- Devpost storage winners (Shard, ByteScatter, Library of Mestionora, Storz, DMedico, Nym Eternity Service 2.0, Sovereign Keep, nfinite.space):
  - https://devpost.com/software/shard-2kvsch
  - https://devpost.com/software/bytescatter
  - https://devpost.com/software/library-of-mestionora
  - https://devpost.com/software/search?query=is%3Awinner%20distributed%20file%20storage%20encrypted
  - https://devpost.com/software/search?query=is%3Awinner%20nfinite.space
  - https://github.com/anomic30/storz
- Imagine Cup: https://imaginecup.microsoft.com/winners and https://blogs.microsoft.com/bayarea/2025/05/13/stanford-students-vie-to-win-the-2025-imagine-cup-with-a-device-to-help-people-with-low-vision/
- Google Solution Challenge:
  - https://blog.google/technology/developers/google-student-developer-clubs-solution-challenge-2023/
  - https://developers.googleblog.com/en/5-years-of-innovation-student-developers-solving-real-world-problems-using-google-tech/
  - https://blog.google/technology/developers/meet-the-students-that-are-changing-the-world-through-technology/
- Smart India Hackathon 2024: https://www.freepressjournal.in/education/mumbai-3-iit-bombay-teams-win-top-prize-at-smart-india-hackathon-2024
- ETHIndia 2024: https://ethindia2024.devfolio.co/projects
- Storj held-back earnings: https://storj.dev/node/faq/held-back-amount
- Sia storage proofs: https://sia.tech/whitepaper.pdf
- Re-purposed phones as servers: https://arxiv.org/abs/2110.06870 and https://spectrum.ieee.org/smartphone-data-centers
- Google One India prices:
  - https://www.freepressjournal.in/tech/google-one-slashes-prices-on-annual-plans-in-india-what-you-need-to-know
  - https://us.smartprix.com/bytes/google-one-plans-in-india-how-to-buy-google-one-cloud-storage
- Backblaze B2 price: https://www.backblaze.com/cloud-storage/pricing
