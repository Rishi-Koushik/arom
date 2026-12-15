# AROM on Oracle Cloud: setup guide (13 Dec 2026)

This puts AROM on the internet, as decided on 13 Dec (`INTERNET-PLAN.md`): the network (coordinator) on one Oracle Cloud VM, and three more VMs as hosts. Each file keeps 3 encrypted copies on hosts whose hours cover the whole day.

You do the steps that need your Oracle account: signing up, creating the network and the VMs. Everything on the VMs is done by the scripts in `deploy/oracle/`. Budget about an hour, most of it waiting for VMs.

| VM | Shape | Disk | Job | Open to the internet |
|---|---|---|---|---|
| `arom-net` | Ampere A1, 1 core, 6 GB | 47 GB | The network, HTTPS on 443, real mode, network key, nightly backup | 443 (HTTPS), 80 (certificate renewals), 22 (SSH) |
| `arom-host-1` | Ampere A1, 1 core, 6 GB | 47 GB | Standby host, always on (24 h); used only when no other host is online (CONTRACT-CHANGES #12, #14) | 22 only. Port 9001 is open only inside the cloud network |
| `arom-host-2` | same | 47 GB | Host, evening hours (14:00–22:00) | same |
| `arom-host-3` | same | 47 GB | Host, night hours (22:00–06:00) | same |

**What gets installed on the VMs:** Ubuntu packages `python3-venv`, `certbot`, `iptables-persistent` and `curl`. On `arom-net` only, inside `/opt/arom/venv`, the four Python packages in `requirements.txt` (fastapi, uvicorn, httpx, cryptography). The hosts use only Python's standard library. Each VM runs its program as a systemd service that restarts after a crash or a reboot.

**What's protected (CONTRACT-CHANGES #10):** only hosts that have the network key can join. Logins and sign-ups are limited. Hosts refuse the "damage a copy" demo switches, because the network runs in real mode. Hosts can be reached only from inside the cloud network.

---

## Step 0. Oracle account (you)

1. Sign up for Oracle Cloud's Free Tier. It asks for a card to check your identity; Always Free resources aren't charged. I can't do this step for you.
2. **Home region:** Hyderabad (`ap-hyderabad-1`) or Mumbai (`ap-mumbai-1`). You can't change it later.
3. Check the free limits in the console (Governance → Limits): up to 4 Ampere A1 cores and 24 GB of memory in total, and 200 GB of block storage. This plan uses 4 cores, 24 GB and 188 GB.

## Step 1. The cloud network (VCN)

1. **Networking → Virtual cloud networks → Start VCN Wizard → "Create VCN with Internet Connectivity".** Name it `arom-vcn` and keep the default range `10.0.0.0/16`.
2. Open the VCN → **public subnet → its Default Security List → Add Ingress Rules.** Add three rules:

| Source CIDR | Protocol | Destination port | Why |
|---|---|---|---|
| `0.0.0.0/0` | TCP | `443` | The apps reach the network over HTTPS |
| `0.0.0.0/0` | TCP | `80` | Let's Encrypt checks the name when it issues and renews the certificate |
| `10.0.0.0/16` | TCP | `9001` | The network reaches the hosts, inside the cloud network only |

SSH (22) is already open. To make it safer, change that rule's source to your own address (`<your IP>/32`).

## Step 2. Four VMs

For each of `arom-net`, `arom-host-1`, `arom-host-2` and `arom-host-3`: **Compute → Instances → Create instance.**

1. **Name:** as above.
2. **Image:** Canonical Ubuntu 24.04. The plain image, not "Minimal". The aarch64 build is picked for you with the Ampere shape.
3. **Shape:** Ampere → `VM.Standard.A1.Flex`, 1 OCPU, 6 GB memory.
   - **"Out of capacity"?** Retry later, or try another availability domain.
   - For hosts only, the free AMD `VM.Standard.E2.1.Micro` (1 GB) is enough for a host.
4. **Networking:** `arom-vcn`, its public subnet, **assign a public IPv4 address**.
5. **SSH keys:** "Generate a key pair for me" and download the private key, or paste your own public key. Use the same key for all four VMs.
6. **Boot volume:** specify a custom size: 47 GB.
7. **Advanced options → Management → Paste cloud-init script:** this step is optional (the installers do it too), but it saves time.
   - For `arom-net`: the contents of `deploy/oracle/cloud-init-net.yaml`.
   - For the hosts: `deploy/oracle/cloud-init-host.yaml`.
8. Create it. Note each VM's **public IP** and **private IP** (10.0.0.x).

## Step 3. Pack and copy the code (on this laptop)

```powershell
powershell -ExecutionPolicy Bypass -File D:\Claude\Project1\deploy\oracle\make-bundles.ps1
```

This makes `deploy\oracle\out\arom-server.tgz` and `arom-host.tgz`. They hold code only: no data, no keys.

Windows' SSH refuses a private key that other users can read. Fix it once (change the path to where your key is):

```powershell
$key = "$HOME\Downloads\arom.key"; icacls $key /inheritance:r /grant:r "$($env:USERNAME):(R)"
```

Copy the bundles (change the IPs):

```powershell
scp -i $key D:\Claude\Project1\deploy\oracle\out\arom-server.tgz ubuntu@<arom-net public IP>:
```

```powershell
foreach ($ip in "<host-1 public IP>", "<host-2 public IP>", "<host-3 public IP>") { scp -i $key D:\Claude\Project1\deploy\oracle\out\arom-host.tgz "ubuntu@${ip}:" }
```

## Step 4. The network (on `arom-net`)

```powershell
ssh -i $key ubuntu@<arom-net public IP>
```

Then, on the VM:

```bash
mkdir -p ~/arom && tar -xzf ~/arom-server.tgz -C ~/arom
sudo bash ~/arom/deploy/oracle/install-net.sh <public IP with dashes>.sslip.io
```

- **The name:** for public IP `140.238.10.20`, it's `140-238-10-20.sslip.io`. Anyone can use that name, it points at that IP, and it needs no account. If you own a domain, point an A record at the IP and use that name instead.
- **certbot asks two things:** an email address for expiry notices (yours, typed by you), and whether you agree to Let's Encrypt's terms. The certificate renews by itself.
- **No questions:** add `--agree-tos` once you've agreed to Let's Encrypt's Subscriber Agreement. Without `--email you@example.com` it registers with no email (no expiry reminders; renewal is still automatic).
- **The script also:**
  - writes `/etc/arom/config.json` (real mode, port 443, the login limits)
  - makes a random **network key** in `/etc/arom/coordinator.env`, readable only by root and the service
  - opens 80 and 443 in the VM's own firewall
  - starts `arom-coordinator`
  - switches on the nightly backup (I9): every night at 03:30 IST, 7 days kept
- **Check it from this laptop:**

```powershell
Invoke-RestMethod https://<name>/api/status
```

It should show `demo_mode : False`.

- **Show the network key** on the VM (the hosts need it):

```bash
sudo grep BZ_NETWORK_KEY /etc/arom/coordinator.env
```

Keep it like a password. Paste it only into the host setup prompt in step 5; don't send it in chat or email.

- **Standby host (CONTRACT-CHANGES #12):** to keep a cloud host out of the way while people's own devices host, name it in the env file and restart:

```bash
echo 'BZ_STANDBY_HOSTS=<the cloud host's provider id>' | sudo tee -a /etc/arom/coordinator.env
sudo systemctl restart arom-coordinator
```

It then takes copies only while no other host is online with room, and serves downloads only when no other holder answers. The live network has `arom-host-1` as its standby.

- **One copy, placed on hosts that are on (CONTRACT-CHANGES #14):** `/etc/arom/config.json` has `"replicas": 1` and `"dynamic_placement": true`. A copy parked on the standby moves to a person's device as soon as one is on. For more safety, raise `replicas` and restart.
- **Network key: OFF since 15 Dec 2026** (prototype; owner's choice). Any Echidna's Source download can join as a host. To turn it back on, see CONTRACT-CHANGES "Network key switched off".
- **Lifting a suspension the network caused** (for example relay timeouts): `cd /opt/arom/app && sudo /opt/arom/venv/bin/python -m coordinator.admin --config /etc/arom/config.json show`, then `... reinstate <host> --why "<reason>"`.

## Step 5. The three hosts (on each `arom-host-N`)

```powershell
ssh -i $key ubuntu@<host-1 public IP>
```

Then, on the VM:

```bash
mkdir -p ~/arom && tar -xzf ~/arom-host.tgz -C ~/arom
sudo bash ~/arom/deploy/oracle/install-host.sh https://<name> morning --name arom-host-1 --net-ip <arom-net PRIVATE IP>
```

- It asks for the network key once, without showing it. Then it joins the network and starts `arom-host`.
- **Hours:** use `evening --name arom-host-2` on the second host and `night --name arom-host-3` on the third. The three shifts together cover 24 hours, which is the coverage rule.
- **Only one host for now** (e.g. no free A1 capacity): use `always` (on 24 h) on that host. Every file then has just 1 copy and the app shows a warning; files uploaded after the shift hosts join get 3 copies.
- **`--net-ip`:** points `<name>` at the network's private address in `/etc/hosts`, so the hosts' calls to the network stay inside the cloud network. The certificate still matches, because the name is the same.
- **Each host offers 30 GB** (`--capacity-gb` to change it). Port 9001 is opened only to `10.0.0.0/16`.
- **Check from this laptop:**

```powershell
(Invoke-RestMethod https://<name>/api/providers).providers | Select-Object name, state, status, url
```

You should see 3 hosts with `10.0.0.x` addresses. New hosts start in `vetting`; that's normal, and they still take copies.

## Step 6. Use it, and check it end to end

1. **AROM (laptop):** Network → **Change** → `https://<name>`. Sign up with a **test** account (`something@example.com`), upload a file, and wait until it shows 3 copies. Download it again and compare.
2. **The same check from the command line**, without the app:

```powershell
python D:\Claude\Project1\tests\bzcli.py --server https://<name> signup test1@example.com
```

Then use its `upload`, `where` and `download` commands (`python tests\bzcli.py --help`).

3. **A forced host restart:** on the host that's on now (check its hours), run `sudo systemctl restart arom-host`, or `sudo reboot` to test a full reboot. The file must still download, and the host must come back by itself:

```bash
sudo systemctl status arom-host --no-pager
```

4. **A network restart:** on `arom-net`, run `sudo systemctl restart arom-coordinator`. Accounts and files are still there afterwards.
5. **Logs:**
   - network: `sudo journalctl -u arom-coordinator -n 100 --no-pager`
   - host: `sudo journalctl -u arom-host -n 100 --no-pager`
   - Account names aren't logged, and the key is never written to a log.

## Step 7. Backups (I9)

- **List them:** `sudo ls -l /var/backups/arom`
- **Make one now:** `sudo systemctl start arom-backup`
- **What's in one:** a consistent copy of `coordinator.db` (where every file is and every account), `receipt_key.pem` (signs storage receipts), and `staging/` (uploads that don't have 3 copies yet).
- **They stay on the same VM.** They protect against a broken database or a bad change, not against losing the VM. To keep one off the VM:

```bash
sudo install -m 644 -o ubuntu "$(sudo ls -1t /var/backups/arom/*.tar.gz | head -1)" ~/latest-backup.tar.gz
```

Then, on this laptop:

```powershell
scp -i $key ubuntu@<arom-net public IP>:latest-backup.tar.gz D:\Claude\
```

- **Restore:**

```bash
sudo systemctl stop arom-coordinator
sudo tar -xzf <backup>.tar.gz -C /var/lib/arom/data && sudo chown -R arom:arom /var/lib/arom/data
sudo systemctl start arom-coordinator
```

## Updating the code later

Run step 3 again (pack and copy), then on each VM unpack and run the same installer again. It replaces the code and keeps the config, the network key, the certificate, the hosts' identities and all data. The previous code stays in `/opt/arom/app.old` or `/opt/arom/host.old`.

## For the event (18 Dec)

- **Everyone at the venue may share one public address.** The defaults allow 10 sign-ups per address per hour, and 10 wrong passwords per address in 15 minutes. Raise them for the day in `/etc/arom/config.json` (`auth_limits`), then run `sudo systemctl restart arom-coordinator`.
- **Keep the LAN backup ready:** if the venue's internet fails, `python run.py --lan` on a laptop still runs everything on the local Wi-Fi.
- **Oracle may reclaim Always Free VMs that stay almost idle for about 7 days.** Upgrading the account to Pay As You Go removes that risk; it's still free within the Always Free limits. Check Oracle's page for the exact rules.
- **Cost guard (quota policy `always-free-only`, set 13 Dec).** Governance → Quota policies, in the root compartment:
  ```
  zero compute-core quotas in tenancy
  set compute-core quota standard-a1-core-count to 4 in tenancy
  set compute-core quota standard-e2-micro-core-count to 2 in tenancy
  zero compute-memory quotas in tenancy
  set compute-memory quota standard-a1-memory-count to 24 in tenancy
  set block-storage quota total-storage-gb to 200 in tenancy
  ```
  Oracle then refuses to create any VM shape or disk beyond the Always Free amounts, even after an upgrade to Pay As You Go. It doesn't cover every paid service (databases, load balancers and so on), so still create only what this guide lists.
- **Disk budget:** boot disks count against the 200 GB. The two Micro VMs use 94 GB, which leaves room for about two A1 VMs (about 47–50 GB boot disk each), not three. Plan the A1 hosts as two VMs of 2 cores / 12 GB.

## What this setup does not do (yet)

- ~~Home laptops and phones can't be hosts.~~ **Done (CONTRACT-CHANGES #11, 13 Dec):** a host on any Wi-Fi or mobile data runs in relay mode (`--advertise-host relay`; the Echidna's Source apps always do) and connects out to the network, so the network never has to reach it. The old AROM Host app still can't (it only knows direct addresses).
- **"Read straight from a host when the network is down" doesn't work from outside the cloud.** Cloud hosts have private addresses only, and relay hosts can only be reached through the network (Clear Sky skips them). That fallback works on the LAN setup.
- **One network VM:** if `arom-net` is down, nobody can upload or download. Copies on the hosts stay safe.
- **Still open:** email verification (I4, needs your mail account), the per-account space limit (I6), resumable uploads (I8). Sessions don't expire. CORS allows every origin; that's safe here, because sign-in uses a token rather than cookies.

## Troubleshooting

| Problem | Check |
|---|---|
| `install-net.sh` fails at the certificate | Port 80 open in the security list (step 1) and in the VM's firewall (`sudo iptables -L INPUT -n`)? Is the name right? `sslip.io` names share Let's Encrypt's limits with other users: if it says "too many certificates", wait or use your own domain |
| The network doesn't answer on 443 | Run `sudo journalctl -u arom-coordinator -n 50 --no-pager`. Is port 443 in the security list? |
| A host says "needs its network key" | `sudo rm /etc/arom/host.env`, then run `install-host.sh` again and paste the key from `arom-net` |
| A host joined but gets no copies or checks | Is port 9001 open from `10.0.0.0/16` (step 1)? Test from `arom-net`: `curl http://<host private IP>:9001/health` |
| A dry run with `--test-cert` | That certificate isn't trusted, so hosts and apps refuse it. Remove it with `sudo certbot delete --cert-name <name>`, then run the installer again without `--test-cert` |
