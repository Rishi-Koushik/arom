# Handoff: take AROM from LAN-only to the internet (13 Dec 2026)

You're picking this up from another chat. Read this file, then `INTERNET-PLAN.md` (the plan, with decisions I1–I9), then `SUPREME-README.md` (the whole project in one file). Hack With Hyderabad 4.0 is on **18 Dec 2026**.

## 1. What the owner decided
- **13 Dec:** AROM is no longer "same Wi-Fi only". It must work **across the whole internet**.
- **The network (coordinator) runs in the cloud** on an Oracle Cloud VM. Three more Oracle VMs are the hosts that keep the copies (each file = 3 encrypted copies on hosts with different daily hours).
- **Not decided yet:** which of I1–I9 in `INTERNET-PLAN.md` to build. The previous chat recommended I1, I2, I3, I9 as CONTRACT-CHANGES #10, I5 option (a), plus four Oracle VM setup scripts. **Ask the owner before building any of it.**
- **Update (13 Dec, later):**
  - **Approved and built:** I1, I2 and I3 as CONTRACT-CHANGES #10 (now the latest entry; the next is #11), I9, I5 (a), `ORACLE-SETUP.md` and `deploy/oracle/`.
  - **Where:** built on a second laptop, in a copy of `D:\Claude` unpacked from `AROM-project-full.zip`. Those changes have to be copied back to the laptop that runs the live network.
  - **Not done yet:** the Oracle steps themselves (the owner's account and VMs) and the end-to-end check against the cloud.
- **Live on Oracle (13 Dec, evening):**
  - **Network:** `arom-net`, `VM.Standard.E2.1.Micro` (free; A1 was out of capacity), at **`https://129-203-105-94.sslip.io`** (private 10.0.0.241). Real mode, network key on, Let's Encrypt (no email, auto-renews), nightly backup.
  - **Host:** one, `arom-host-1` (free Micro, private 10.0.0.41), hours `always`, 30 GB. Files get **1 copy** until more hosts join. `install-host.sh` now accepts `always`; `install-net.sh` has `--agree-tos`.
  - **Checked:** an encrypted upload, download (bytes identical) and delete over the public address; demo switches 409; hosts without the key 403; port 9001 closed to the internet.
  - **Apps:** AROM and AROM Host now default to the cloud address (`bz-app/src/api.js`, `bz-host/src/link.js`). A LAN or localhost network is still a choice under Network → Change, and only then does AROM auto-start a local one. Rebuilt here with `npx tauri build --no-bundle`; not copied over the installed apps.
  - **Not yet:** a laptop or phone as a host over the internet (I7: the network can't reach a device behind home Wi-Fi), the Android APK rebuild, and accounts: the cloud starts empty, so everyone signs up again there.
  - **SSH:** key `~/.ssh/arom_oracle` on the second laptop, user `ubuntu`.

## 2. The project in one paragraph
- **Root:** `D:\Claude\project1` (Python). Coordinator = FastAPI + SQLite (`coordinator/`). Host program = stdlib only (`provider/`), run as `python -m provider`. Launcher `run.py`. Browser crypto `webcrypto/`. System tests in `tests/`.
- **Apps (Tauri 2):** AROM (requester) in `D:\Claude\bz-app`, AROM Host in `D:\Claude\bz-host`. Built apps: `D:\Claude\AROM\AROM.exe`, `D:\Claude\AROM\AROM Host.exe`, and copies in `project1\share\`.
- **Front-end copy for later:** `D:\Claude\AROM-Frontend` (refresh with its `sync.ps1`; one way, the app projects stay the source).
- **Contract:** `CONTRACT.md` is the source of truth. `CONTRACT-CHANGES.md` is append-only; the latest entry is **#9** (a host can change its address). The next change is **#10**.
- **LAN audit and earlier decisions:** `LAN-MVP-AUDIT.md`. D1, D2, D4, D7 are built. D3 (resumable uploads), D5 (start at boot), D6 (move a host's folder) were never approved.

## 3. Rules the owner set (keep them)
- **Explain first, build only after the owner's OK.** Contract changes need the owner's explicit OK. Record each one in `CONTRACT-CHANGES.md`, and update `CONTRACT.md`, the module READMEs, `SUPREME-README.md` and `TEST-CATALOGUE.md`.
- **No new packages** (pip, npm, crates, Tauri plugins) without asking. Coordinator: fastapi, uvicorn, httpx, cryptography only. `provider/`, `placement/`, `shared/` are standard library only. Server tools installed on a VM (certbot, a service file) are infrastructure, but still say so first.
- **Never send or store the password.** The encryption key stays in memory, except the owner-approved desktop seals (Windows DPAPI, phone fingerprint). The host token never reaches the web page.
- **Privacy:** never put the owner's email or personal data in requests to outside services. Test accounts use `*@example.com`. Never log emails, codes or SMTP logins; the SMTP login only comes from env `BZ_SMTP_USER` / `BZ_SMTP_PASSWORD`. Never send real email without asking.
- **Live data:** never hand-edit `project1\data`. `run.py --reset` deletes only `ROOT\data`. Never run `--exit` on host `0a9012b2…`.
- **Stop only programs you started.** Opening AROM.exe auto-starts the live network (`run.py --lan`); don't launch the installed apps just to check something.
- **Never weaken or delete tests.** Report results honestly.
- **Laptop 2** (`192.168.29.191`, agent port 9002, storage `E:\`) is driven by the owner by hand: give PowerShell commands. Its Claude only touches `C:\bz` and `E:\`.
- **The owner creates cloud accounts and enters card details.** You can't sign up or enter payment details. Prepare the scripts and the steps.

## 4. Facts checked on 13 Dec (relevant to the internet move)
- **Coordinator HTTPS:** `python -m coordinator --ssl-certfile … --ssl-keyfile …` works. Hosts verify the certificate by default; `--insecure-tls` is only for self-signed test certificates.
- **Real mode** (`run.py --real` or config `"demo_mode": false`) forces real time and makes every `/api/demo/*` call answer 409 `NOT_DEMO_MODE` (`coordinator/deps.py:62`).
- **But the host program has no demo-mode guard:** `provider/agent.py` `do_POST` accepts `/demo/*` (tamper, bitrot, wipe, offline) from anyone holding the host token. That's I1.
- **CORS** is `allow_origins=["*"]` (`coordinator/app.py:48`).
- **No login or sign-up rate limit** exists yet. Only email codes have limits (#7). That's I2.
- **Anyone can register a host** (`POST /api/providers/register` needs no key). That's I3.
- **The network pushes to hosts** (it calls each host's URL to store copies and run checks). So hosts must be reachable from the coordinator. Home laptops and phones behind a router can't be, which is I7 (large, after 18 Dec).
- **Laptop 1's own Wi-Fi IP changed** from `192.168.29.96` (in all the LAN guides) to `192.168.29.97`. Irrelevant once the coordinator is in the cloud, but the LAN guides are stale.

## 5. Oracle facts the plan relies on (double-check in the Oracle console)
- Always Free: up to 4 Ampere A1 cores and 24 GB RAM total (up to 4 VMs), 2 small AMD VMs, 200 GB disk total. Plan: 4 × A1 (1 core, 6 GB, 47 GB boot) = 188 GB.
- Free A1 capacity is often unavailable in busy regions; retry, or use the AMD VMs for some hosts.
- Idle Always Free VMs can be reclaimed after about 7 days of very low use.
- Ports are closed by the VCN security list **and** the VM's own firewall (Ubuntu images ship iptables rules): open 443 on `arom-net` in both.

## 6. Suggested order once the owner says go
1. Build the approved code items (I1 host demo guard, I2 limits, I3 network key) with tests, as #10.
2. Write `ORACLE-SETUP.md` plus one cloud-init script per VM:
   - `arom-net`: Python, the project, certbot for `<public-ip>.sslip.io` (or the owner's domain), the coordinator as a systemd service in real mode with HTTPS on 443, nightly DB backup (I9).
   - `arom-host-1..3`: Python, `bz-host-kit.zip` contents, `python -m provider --coordinator https://<name> --port 9001 --data-dir /var/lib/arom --schedule morning|evening|night --capacity-gb 30 --yes` as a systemd service. `--advertise-host auto` (the default) picks the VM's private 10.0.0.x address towards the coordinator, as long as the coordinator URL resolves to its private IP inside the VCN (or pin `--advertise-host <private IP>`).
3. Point AROM and the phone app at `https://<name>` (the app's "Network: Change" control).
4. Run the system tests locally (section 7), then an end-to-end check against the cloud: upload, 3 copies stored, download, a forced host restart.
5. Keep the LAN mode working as the venue backup.

## 7. How to test
- Set `$env:PYTHONIOENCODING = "utf-8"` first when redirecting output.
- Unit: `python -m unittest discover -s <module> -p "test_*.py"` for `coordinator` (47), `placement` (18), `integrity` (19), `provider` (15), `ledger` (6), `launcher` (6); `webcrypto` needs `-t .` (9).
- System (from `project1`): `tests\e2e_test.py`, `email_test.py`, `https_test.py`, `realtime_test.py`, `resilience_test.py`, `safety_test.py`, `address_test.py`, `chaos.py`. All passed on 12 Dec after #9.
- Apps: `npx tauri build --no-bundle` in `bz-app` / `bz-host`, then copy `bz-requester.exe` → `D:\Claude\AROM\AROM.exe` + `share\AROM.exe`, and `bz-host.exe` → `D:\Claude\AROM\AROM Host.exe` + `share\AROM-Host.exe`. Then run `D:\Claude\AROM-Frontend\sync.ps1`.
- Android APK is still the pre-#7 build; rebuild only with the phone connected (`npx tauri android build --apk --debug --target aarch64`, then `adb install -r`).
