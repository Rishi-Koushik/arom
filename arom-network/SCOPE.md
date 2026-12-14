# First prototype: what it can and cannot do

**Setting:** LAN only, meaning everyone is on the same Wi-Fi or phone hotspot. One laptop runs the coordinator. Hosts are either simulated on that laptop or real teammates' laptops (and optionally an old Android phone).

**Labels:**
- **[Core]:** must work in the demo.
- **[Stretch]:** build it if time allows; drop it first if not.

---

## ✅ It can

### Accounts and privacy
- **[Core]** Create a user account (name + password) and log in. The password never leaves the browser; keys are derived on the device.
- **[Core]** Compress and encrypt every file **in the browser** (AES-256-GCM, one key per file) before upload. File names are encrypted too. The coordinator and the hosts only ever see ciphertext.
- **[Core]** Keep keys in memory only. A page reload asks for the password again.

### Hosts and usage times (your 3-place idea)
- **[Core]** Register a host device. Account creation asks for: name, owner, device type, space offered, and **when the device is usually on**. Choose a preset (morning / evening / night shift, office hours, student laptop, college lab, always on) or enter custom hours.
- **[Core]** Run hosts on one laptop (6 simulated devices) or on 2–6 real laptops on the same Wi-Fi.
- **[Stretch]** Describe the hours in plain words ("weekdays 9 to 6", "raat 10 se subah 7"). AI turns that into a schedule, with an offline rules fallback.
- **[Stretch]** Use an old Android phone as a host (Termux).

### Storage and 24/7 access
- **[Core]** Store every file as **3 encrypted copies on 3 different devices**, chosen so their usage hours **together cover all 24 hours**. The app shows coverage %, and names any gap if full coverage is impossible.
- **[Core]** Download at any time at least one of the 3 devices is on. A corrupted copy is detected by its hash and **never served**.
- **[Core]** Let devices switch off on schedule **without** raising alarms or losing data.
- **[Core]** Hold a new upload on the coordinator until all 3 copies are delivered (devices that are off get their copy when they switch on), then delete it from the coordinator.

### Integrity and self-healing
- **[Core]** Spot-check every copy with **Merkle proofs**, but only during hours its device is supposed to be on.
- **[Core]** Detect, in demo time:
  - a corrupted ("ransomware") copy, on its next check (seconds)
  - a device that **should** be on but isn't (~12 s)
  - a device that never comes back (12 simulated hours ≈ 2 minutes)
- **[Core]** Re-create lost or corrupted copies on another device whose hours fill the gap, getting back to 3 copies automatically.
- **[Core]** Track host reputation. New hosts are "vetting" until they pass 10 checks.
- **[Core]** Handle a graceful exit: a host can leave, and its copies move elsewhere first.
- **[Core]** Issue a **signed storage receipt** per file, plus a "verify my file now" button.
- **[Stretch]** **AI learns each device's real on-hours** from heartbeats, prefers devices that keep their promises, and shows an insight when a promise is broken.

### Money (demo credits)
- **[Core]** Bill users per GB-month in tiers. Pay hosts per GB-hour of **verified** storage; hours that are scheduled off still count, unexpected outages don't. Hold back part of new hosts' pay; release it on graceful exit, forfeit it on cheating.
- **[Core]** Compare the bill with Google One and Backblaze B2.
- **[Core]** Run on a demo money scale (1 MB billed as 1 GB) so the counters visibly move. It's labelled on screen.

### Demo
- **[Core]** A simulated clock: 1 day ≈ 4 minutes, so judges watch devices hand over at 06:00, 14:00 and 22:00.
- **[Core]** A live dashboard: a 24-hour ring of device schedules, copies per file, a proof/repair feed, and counters.
- **[Core]** Demo buttons: switch a device off/on, "ransomware" a copy, bit-rot, wipe a device, jump the clock.
- **[Core]** One-command start (`python run.py`), LAN mode (`--lan`) and a clean reset (`--reset`).
- **[Stretch]** Share a file with a link. The key lives in the link's `#` part and never reaches the server.
- **[Stretch]** Change a host's hours later and re-check coverage.

---

## ❌ It cannot (yet)

| Limitation | Why / what's next |
|---|---|
| Work over the internet | No NAT traversal, relays or public TLS. LAN/hotspot only. Next: relays or WireGuard. |
| Real money, UPI payouts, KYC | Credits only. UPI comes after the hackathon, with legal review. |
| Open the app over plain `http://<LAN-IP>` on other laptops | Browsers only allow Web Crypto on HTTPS or `localhost`. Use the coordinator laptop via `localhost`, or `run.py --https` (self-signed; accept the warning once). |
| Prove that the 3 copies are physically separate | Two hosts could secretly share one copy. Needs proof-of-replication; out of scope. |
| Stop one person registering many fake hosts (Sybil) | Only vetting + reputation. Real identity checks come later. |
| Stop a host from **copying** the encrypted file | It can copy it, but can't read it. |
| Recover a forgotten password | By design: no one else holds your keys. |
| Big files | Tested up to ~100 MB per file. No resumable uploads, no folder sync, no desktop client. |
| Survive the coordinator dying | Single point of failure. Metadata isn't replicated yet. |
| Versioning or time-locked (undeletable) backups | Planned. Not in this prototype. |
| A mobile app | The web app works in a phone browser. Phone hosting is only via Termux. |
| Guarantee 24/7 access when hosts' combined hours have a gap | It warns and asks for another host instead. |
| Legal and compliance flows (DPDP consent, takedowns, ToS) | Phase 2. |
| Scale | Designed for ~10 hosts and a few hundred files. Placement search is brute force. |
| Strong security hardening | No rate limiting or audit logs; simple tokens. Assumes a friendly LAN. |

---

## The 3-copy design in one line
Each file = **3 full encrypted copies** on **3 devices with different usage times**. At any hour at least one is on, so the file is reachable 24/7, and losing any 2 devices still loses nothing.

**Trade-offs:**
- **Cost:** it uses 3× the space, versus 1.67× for erasure coding. The pricing in `CONTRACT.md` §15 accounts for this.
- **Why copies:** erasure coding needs several devices on *at the same time*. Full copies only need one.
- **Later:** move to 2-of-3 erasure coding where hosts' hours overlap.
