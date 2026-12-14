# Module 09: Launcher, LAN setup, demo reset

| | |
|---|---|
| **Model** | Sonnet 5.5 |
| **Effort** | low |
| **Priority** | Core |
| **Time budget** | 45–60 min |
| **Depends on** | `CONTRACT.md` §2, §3, §6. Only starts other modules' processes; doesn't import their code. |

## Read first
1. `../README.md` §4 (how to run)
2. `../CONTRACT.md` §2 (commands and ports), §3 (config), §6 (presets)
3. `../provider/README.md` (the provider's command-line flags)

## Your job
One command that starts the whole demo on one laptop, plus helpers for real devices on the same Wi-Fi. Windows first, but it must also work on macOS/Linux.

## You own
- `ROOT/run.py`: only `from launcher.main import main; main()`
- `launcher/` (package, stdlib only; `cryptography` only for `--https`)

## Commands
```
python run.py                       # coordinator + 6 hosts on this laptop, opens web app + dashboard
python run.py --providers 3         # fewer hosts (1–9)
python run.py --speed 60            # clock speed override (writes data/run-config.json and sets BZ_CONFIG)
python run.py --lan                 # coordinator only, bound to 0.0.0.0; prints the command for teammates' laptops
python run.py --lan --real          # the same, in real mode: demo_mode false, real IST clock, demo buttons refused
python run.py --https               # self-signed cert in data/tls/, starts the coordinator with --ssl-* (see webcrypto README)
python run.py --reset [--yes]       # delete ROOT/data (asks first unless --yes); never touches anything else
python run.py --dry-run             # print the commands without running them
```

## Requirements

### Starting the processes
1. **Start the coordinator:** `python -m coordinator --port 8000` as a child process. Poll `GET /api/clock` until it answers (timeout 20 s; print the log tail on failure).
2. **Start the hosts** (local mode, non-interactive) with these 6 profiles.
   - **Three shift devices** (A morning, B evening, C night) together cover 24 h, so every file lands on them.
   - **The rest are spares** for repairs. Old-Phone-F charges overnight, so it can replace the night device with full coverage.
   - **No always-on host** by default. It would grab a copy of every file and hide the "different hours" idea.

| port | name | owner | device | schedule preset | capacity |
|---|---|---|---|---|---|
| 9001 | Lab-PC-A | Ravi | desktop | `morning` (06–14) | 20 GB |
| 9002 | Hostel-Laptop-B | Sana | laptop | `evening` (14–22) | 10 GB |
| 9003 | Library-Desktop-C | Arjun | desktop | `night` (22–06) | 20 GB |
| 9004 | Faculty-PC-D | Meera | desktop | `office` (Mon–Fri 09–18) | 15 GB |
| 9005 | Student-Laptop-E | Kiran | laptop | `student` (17–01) | 8 GB |
| 9006 | Old-Phone-F | Divya | phone | `night` (22–06, on its charger) | 4 GB |

   Use `--data-dir data/providers/p<n>`, `--advertise-host 127.0.0.1` (local mode) and `--yes`. Wait for all hosts to appear in `GET /api/providers`.

### Logs, browser, shutdown
3. **Logs:** each child writes to `data/logs/<name>.log`. The console shows a compact status line every 10 s: sim time, hosts online/total, files, repairs.
4. **Browser:** open `http://localhost:8000/` and `/dashboard/` with `webbrowser`, unless `--no-browser`. Use `localhost`, because Web Crypto needs a secure context.
5. **Ctrl+C** stops every child cleanly.
   - On Windows, start children with `CREATE_NEW_PROCESS_GROUP`, then `terminate()`.
   - After 5 s, `kill()` any that are left.
   - Never leave orphans holding ports.

### LAN and HTTPS
6. **`--lan`:**
   - Detect the LAN IP (UDP-connect trick) and start only the coordinator.
   - **Print, ready to copy:**
     - the provider command for teammates, with the IP filled in
     - the web app URL
     - the dashboard URL
     - a reminder to allow Python through Windows Firewall on **Private** networks
     - a reminder to prefer a phone hotspot over venue Wi-Fi
7. **`--https`:**
   - Generate a self-signed certificate for the LAN IP + `localhost` (`cryptography`, valid 30 days) in `data/tls/`.
   - Start the coordinator with `--ssl-certfile` / `--ssl-keyfile`.
   - Print that browsers will show a warning to accept once.

### Reset
8. **`--reset`:**
   - Resolve the path, and refuse unless it is exactly `ROOT/data`.
   - Delete it and recreate it empty.

## Tests
- `--dry-run` output for local and `--lan` mode.
- Reset refuses any path outside `ROOT/data`.
- Manual: `python run.py` brings up 6 hosts within 20 s. Ctrl+C leaves no python processes listening on 8000 or 9001–9006 (`netstat -ano | findstr :900`).

## Definition of done
CONTRACT §17, and the manual test passes on Windows.

## Status (built 3 Dec 2026)
- **Works:** every command above.
  - **Children:** run in their own process groups and log to `data/logs/<name>.log`; there's a status line every 10 s.
  - **Shutdown:** Ctrl+C or Ctrl+Break stops every child, with a kill after 5 s.
  - **`--speed`** writes `data/run-config.json` and sets `BZ_CONFIG`.
  - **`--real`** (10 Dec) writes `"demo_mode": false` into the same file, so the clock is real IST time at speed 1 and `/api/demo/*` and `POST /api/clock` answer 409. Combine it with `--lan` for a real LAN network. The start-up banner prints the mode.
  - **`--https`** makes a 30-day self-signed certificate for localhost + the LAN IP in `data/tls/` and passes `--insecure-tls` to local hosts.
  - **`--reset`** refuses any path except exactly `ROOT/data`.
  - **Browser:** opens the web app/dashboard only once they exist (front end later).
- **Additions:** profiles 7–9 for `--providers 7..9`: Lab-PC-G (lab), Spare-Laptop-H (morning), Spare-Desktop-I (evening). Still no always-on host.
- **Verified:**
  - `tests/smoke.py`: 6 hosts registered 2 s after `python run.py`, and a clean shutdown leaves nothing listening on 8000 or 9001–9006.
  - 6 unit tests: dry-run in local, LAN, HTTPS and real modes; reset safety; certificate SANs.
- **How to run:** `python run.py` (see Commands). Two-laptop test: `tests/LAN-TEST.md`.
