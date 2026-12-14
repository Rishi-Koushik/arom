# AROM on the internet: plan (13 Dec 2026)

**Owner's decision (13 Dec):** AROM moves from "same Wi-Fi only" to the whole internet. The network (coordinator) runs on an Oracle Cloud VM. This file lists what already works, what must change, and the decisions (I1–I9) that need the owner's OK before any code or contract change is made. Hack With Hyderabad 4.0 is on 18 Dec.

## 1. What already works over the internet
- **Encryption stays on the device.** Hosts and the coordinator only ever see BZ1 ciphertext. The password never leaves the device.
- **HTTPS on the coordinator:** `python -m coordinator --ssl-certfile … --ssl-keyfile …` already exists. Hosts check the certificate by default. `--insecure-tls` is only for self-signed test certificates.
- **Real time:** `run.py --real` / `"demo_mode": false`. In real mode the coordinator refuses clock changes and every `/api/demo/*` call (409 `NOT_DEMO_MODE`).
- **Hosts that change address** (#9): a host's heartbeat carries its address.
- **Email verification** (#7): ready, off until a real mail account is set up (`EMAIL-SETUP.md`).
- **Account names hidden** in views that need no login (#8).

## 2. Proposed setup (Oracle Always Free)
Oracle's Always Free tier gives up to 4 Ampere A1 cores and 24 GB RAM in total (split across up to 4 VMs), 2 small AMD VMs, and 200 GB of disk in total.

| VM | Shape | Disk | Job |
|---|---|---|---|
| `arom-net` | A1, 1 core, 6 GB | 47 GB | The network (coordinator), HTTPS on 443 |
| `arom-host-1` | A1, 1 core, 6 GB | 47 GB | Host, morning hours |
| `arom-host-2` | A1, 1 core, 6 GB | 47 GB | Host, evening hours |
| `arom-host-3` | A1, 1 core, 6 GB | 47 GB | Host, night hours |

- Total 188 GB of the free 200 GB, so each host can offer roughly 30 GB.
- **Region:** Hyderabad (`ap-hyderabad-1`) or Mumbai. Free A1 machines are often "out of capacity" in busy regions. If so, retry later, or use the 2 small AMD VMs for two of the hosts.
- **All 4 VMs in one virtual network (VCN).** The network talks to the hosts on their **private** addresses (10.0.0.x), so host traffic never crosses the open internet. Only port 443 on `arom-net` is open to the world.
- **A name for HTTPS:** a free name like `<public-ip>.sslip.io` (no account needed), or a domain you own. Certificate from Let's Encrypt (`certbot`, installed on the VM, not in the app).
- **Each VM runs its program as a service** that restarts after a crash or reboot. I'll write the setup script for each VM (paste into Oracle's "cloud-init" box when creating it).
- **You do:** create the Oracle account (it needs your card for identity; Always Free isn't charged), create the 4 VMs, and paste the scripts. I can't sign up or enter card details for you.

## 3. What must change (decisions for the owner)

| # | Change | Why | Size | Contract |
|---|---|---|---|---|
| **I1** | **Host demo switches off outside demo mode.** `/demo/tamper`, `/demo/bitrot`, wipe and offline answer 409 unless the network is in demo mode | On the internet, anyone who learns a host's token could wipe or corrupt its copies through these switches | Small | #10, changes host §9 |
| **I2** | **Login and sign-up limits.** After 10 wrong passwords for a name or from one address in 15 min: 429 `RATE_LIMITED` for 15 min. Same for sign-ups per address per hour | Password guessing from anywhere in the world | Small | additive |
| **I3** | **Host registration needs a network key.** `register` requires a `X-Network-Key` the owner gives to each host; without it 403 | Today anyone who finds the address can register fake hosts and receive copies (SC17) | Small | #10, changes register |
| **I4** | **Turn on email verification** with a real mail account | Sign-ups from strangers | Config only, needs your SMTP login | none |
| **I5** | **Public views need a login or stay public?** `/api/network`, `/api/providers`, `/api/events`, `/api/ledger/summary` need no login. Names are masked (#8), but host names, sizes and activity are visible to the world | Privacy | (a) keep, (b) login needed: the dashboard then needs a login too | (b) is RED |
| **I6** | **Per-account space limit enforced by the network** (the app shows 5 GB free) | Stops one account filling every host | Small | additive (413/507) |
| **I7** | **Home laptops and phones as hosts.** Behind a home router they can't be called by the network. They'd need to fetch their work instead (a "pull" host) or use a relay | Lets anyone's device host | **Large** | big change; after 18 Dec |
| **I8** | **Resumable uploads (= D3 / B2)** | Internet uploads drop more often than Wi-Fi | Medium | additive |
| **I9** | **Nightly backup of the network database** on the VM (a copy kept 7 days) | One VM holds every file's location and every account | Config only | none |

**Recommended for 18 Dec:** I1, I2, I3, I4, I9, and I5 (a). I6 if time allows. I7 and I8 after the hackathon.

**Decided and built (13 Dec, owner: "Yes, build it"):**
- **I1, I2, I3:** built as CONTRACT-CHANGES #10.
  - **I1 differs from the row above in one way:** `offline`/`online` stay allowed on every network, because the desktop AROM Host's Pause button uses them. Only tamper, bitrot and wipe are refused outside demo mode.
- **I9:** built as the nightly backup in the VM setup (`deploy/oracle/arom-backup.py`).
- **I5:** (a), the views stay public. No change.
- **VM setup:** `ORACLE-SETUP.md` + `deploy/oracle/`.
- **Not built:** I4 (needs the owner's mail account), I6 (if time), I7 and I8 (after 18 Dec).

## 4. Risks to know
- **The demo needs the venue's internet.** If the venue Wi-Fi is down or blocks ports, nothing works. Keep the LAN mode as a backup: the code still runs on one laptop with `python run.py`.
- **Owners' direct downloads** (coordinator down) won't reach hosts on private addresses. That fallback works only on the LAN setup.
- **Storing strangers' files** brings legal duties (India's DPDP Act, takedown requests). The legal pages in the apps describe a demo, not a live service.
- **Oracle can reclaim idle Always Free VMs** (very low CPU use for 7 days). Keep them busy or upgrade the account to pay-as-you-go (still free within the limits).
