# Two-laptop test (practical, no front end needed)

**Laptop 1** runs the coordinator and two hosts. **Laptop 2** is a real third host on the same Wi-Fi. You use the command-line app `bzcli` on laptop 1 in place of the web app.

## 0. Before you start (both laptops)
- **Network:** both laptops on the **same Wi-Fi or phone hotspot**. A hotspot is safest: venue/college Wi-Fi often blocks laptop-to-laptop traffic.
- **Python:** 3.12 on both.
- **Laptop 2 needs only 3 folders** from the project: `provider\`, `placement\`, `shared\`. Copy them into an empty folder, e.g. `C:\bz`. They need **no pip packages**.
- **Firewall:** when Windows asks "Allow Python to communicate…", tick **Private networks** and allow it. That's for port 8000 on laptop 1 and port 9001 on laptop 2.

## 1. Laptop 1: start the coordinator and 2 hosts
```powershell
cd D:\Claude\project1
python run.py --reset --yes
python run.py --providers 2 --no-browser
```
- This starts **Lab-PC-A** (morning 06–14) and **Hostel-Laptop-B** (evening 14–22), plus the coordinator on all networks.
- **Find laptop 1's IP:** it's printed as `LAN: http://192.168.x.y:8000/`. Write it down.
- **Clock:** demo speed 360, so 1 simulated hour = 10 s and a full day ≈ 4 min.

## 2. Laptop 2: become the night host
```powershell
cd C:\bz
python -m provider --coordinator http://<LAPTOP-1-IP>:8000 --port 9001 --data-dir data\laptop2 --name Laptop-2 --owner Friend --device laptop --capacity-gb 5 --schedule night --yes
```
- **Check it's reachable:** on laptop 1, open `http://<LAPTOP-2-IP>:9001/`. You should see Laptop-2's status page.
  - If it doesn't load, it's the firewall on laptop 2.
  - If the IP looks wrong (VPN, two network cards), add `--advertise-host <LAPTOP-2-IP>`. A restart with it moves the host; no need to delete its folder (CONTRACT-CHANGES #9).
  - Without that flag, laptop 2 finds its own address before every heartbeat, so a new Wi-Fi IP from the router is picked up by itself.
- **Without `--yes`** it asks the questions interactively, including "When is this device usually ON?".

## 3. Laptop 1: use it
```powershell
python tests\bzcli.py --server http://127.0.0.1:8000 signup me
python tests\bzcli.py hosts
python tests\bzcli.py upload C:\path\to\some.pdf
python tests\bzcli.py where <file_id>
python tests\bzcli.py download <file_id> --out C:\Users\%USERNAME%\Desktop
python tests\bzcli.py verify <file_id>
```
- **`hosts`:** you should see 3 hosts, Laptop-2 with its LAN address.
- **`upload`:** copies go on Lab-PC-A, Hostel-Laptop-B and **Laptop-2**, coverage 100%.
- **`where`:** shows the 3 devices and their addresses. The same record is saved on this laptop.
- **`download`:** decrypted on this laptop.
- **`verify`:** spot-checks every device that's on right now, plus the signed receipt.

## 4. What to try

**a. Laptop 2 receives its copy over Wi-Fi at "night"**
- Wait until the simulated clock passes 22:00 (watch the status line every 10 s).
- Laptop-2's status page shows "Copies held: 1".
- `where` shows its copy as `stored`.

**b. At night, the file comes from laptop 2**
- Between 22:00 and 06:00 sim time, run `download`.
- It says `served by <Laptop-2's id>`. The bytes travelled laptop 2 → laptop 1 and were checked against the fingerprint.

**c. "Off by schedule" is never punished**
- During the day Laptop-2 shows OFF on its status page.
- `hosts` shows it as `offline_expected`. Its reputation doesn't drop.

**d. Pull the plug** (Ctrl+C on laptop 2, or close the lid during its night shift)
- About 12 s later its copy turns `suspect`.
- After 12 sim hours (≈ 2 min) it turns `lost`.
- During the day the file still downloads from Lab-PC-A / Hostel-Laptop-B.
- There's no other night host, so the file shows 2 copies and a night-time coverage gap. That's honest: there's no spare.
- Start laptop 2 again: same command, it reuses `data\laptop2\provider.json`. Its old copy is removed and the file is re-copied.

**e. Ransomware on laptop 2**
- While laptop 2 is on, from laptop 1:
  ```powershell
  Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/demo/providers/<laptop2-id>/tamper
  ```
- Then `verify`: Laptop-2 shows `fail`, its copy is `corrupt`, and it's never served.

## 5. Stop and reset
- Ctrl+C on both laptops.
- `python run.py --reset --yes` on laptop 1 wipes the demo data (only `project1\data`).
- On laptop 2, delete `data\laptop2` to register again from scratch.

## Troubleshooting
| Symptom | Fix |
|---|---|
| Laptop 2: "can't reach the coordinator" | Wrong IP, firewall on laptop 1 (port 8000), or Wi-Fi isolates clients. Try a phone hotspot. |
| Laptop 2 never gets a copy | Laptop 1 can't reach laptop 2: open `http://<LAPTOP-2-IP>:9001/` from laptop 1; fix the laptop 2 firewall or use `--advertise-host`. |
| "the coordinator doesn't know this device" | Laptop 1 was reset. Delete `data\laptop2` on laptop 2 and run the command again. |
| Want to watch things happen | `http://127.0.0.1:8000/api/network` (raw JSON), each host's status page, and `data\logs\*.log` on laptop 1. |
