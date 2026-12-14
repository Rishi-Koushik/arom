# Module 04: Provider (host) agent

| | |
|---|---|
| **Model** | Sonnet 5.5 |
| **Effort** | medium |
| **Priority** | Core |
| **Time budget** | 1.5–2 h |
| **Depends on** | `CONTRACT.md`; imports `shared/merkle.py` (03) and `placement` (02). Both are stdlib-only. |

## Read first
1. `../README.md`
2. `../CONTRACT.md` §2, §4, §5 (clock), §6 (schedules), §9 (**your API**), §12 (Merkle)

## Your job
A small program that runs on any host device (laptop, lab PC, or an old Android phone via Termux). It does three things:
1. Creates the provider account. This is where the device's **usage times** are asked.
2. Stores encrypted copies on disk, answers storage proofs, and sends heartbeats.
3. Behaves "off" outside its usage hours, so the demo shows the schedule idea working.

## You own
- `provider/` (package). **Python standard library only:** `http.server`, `threading`, `urllib.request`, `json`, `hashlib`, `secrets`, `argparse`, `socket`, `os`, `pathlib`. No pip packages.
- Import `from shared import merkle` and `from placement import is_online, validate_schedule, next_change`.
  - If `shared/merkle.py` doesn't exist yet, create `provider/_merkle_tmp.py` from CONTRACT §12 and switch to the shared one when it lands.
  - If `placement` isn't ready, use a temporary `provider/_schedule_tmp.py` and replace it later.

## Command line
```
python -m provider --coordinator http://192.168.1.10:8000 --port 9001 --data-dir data/providers/p1
      [--name Lab-PC-A] [--owner Ravi] [--device laptop|desktop|phone|server] [--capacity-gb 20]
      [--schedule morning | office | '<schedule JSON>' | 'text:weekdays 9 to 6']
      [--advertise-host auto | 192.168.1.23 | relay] [--no-enforce-schedule] [--yes]
python -m provider --data-dir data/providers/p1 --exit        # graceful exit (POST /api/providers/{id}/exit)
```
Env `BZ_NETWORK_KEY`: the network's key, sent only when registering on a network that needs one (CONTRACT-CHANGES #10).

## Requirements

### Account creation
1. If `<data-dir>/provider.json` is missing, create the account:
   - **Ask** (or take from flags): device name, owner name, device type, space to offer (GB), and **"When is this device usually ON and connected?"**
   - **Usage times:** show the presets (from `GET /api/presets`, or a built-in copy), plus "custom" and "describe in words".
   - **Custom** asks for windows (days, start, end).
   - **"In words"** calls `POST /api/ai/parse-schedule`. On 501, fall back to presets. Show the parsed hours and ask to confirm.
   - **Register** with `POST /api/providers/register`. The `url` is `http://<advertise-host>:<port>`. The default, `auto` (CONTRACT-CHANGES #9), is the IPv4 address this device uses to reach the coordinator: a UDP socket "connect" picks the route, and no packet is sent. If the coordinator is on this same device, it's the address of the route to 8.8.8.8 instead. It falls back to 127.0.0.1.
   - **`--advertise-host relay` (CONTRACT-CHANGES #11):** for a device the network can't reach (home Wi-Fi, mobile data, any router). The agent registers with `url: "relay"`, listens on 127.0.0.1 only, and a relay loop long-polls `POST /api/providers/{id}/relay/poll`, runs each task (the same request the network would have sent, §9) against itself and posts the answer to `.../relay/{task}/result` (bodies via `.../relay/{task}/body`). Two pools (14 Dec): up to 3 copies (`/replicas/...`) and up to 4 other tasks (spot-checks, health) at once, and polling never waits for a free worker, so a slow copy never holds up a spot-check. The Echidna's Source host apps always use this.
   - **Save** `provider.json` (CONTRACT §9).
   - **Non-interactive** when `--yes` and every value comes from a flag. The launcher (09) uses this.

### Background threads and on/off behaviour
2. **Threads:**
   - **HTTP server:** `ThreadingHTTPServer` on `0.0.0.0:<port>`.
   - **Clock sync:** every 2 s `GET /api/clock`. Keep `sim_now` and `speed`; compute the current sim time locally between syncs.
   - **Heartbeat:** every `heartbeat_interval_s` (3 s) while **on**. `POST /api/providers/{id}/heartbeat` with `X-Provider-Token`.
3. **On/off state:**
   - **on** = not forced offline **and** (schedule enforcement is off **or** `is_online(schedule, sim_now)`).
   - **While off:** data endpoints return 503 `OFFLINE`, no heartbeats are sent, and `/health` + `/demo/*` keep working.
   - Log every on↔off switch with the sim time.

### Endpoints and storage
4. **Endpoints:** exactly CONTRACT §9. Check `X-Provider-Token` with `hmac.compare_digest`.
   - **`PUT /replicas/{id}`:**
     - stream to `<id>.bz1.tmp`, computing sha256 and leaf hashes as you go
     - compare against `X-SHA256` and `X-Merkle-Root`
     - write the `<id>.leaves` sidecar, then `os.replace` into place
     - 507 if `used + size > capacity`
   - **`POST /audit`:**
     - read each leaf's bytes **from the `.bz1` file** (offset `i*1024`)
     - build the proof from the `.leaves` sidecar with `merkle.merkle_proof`
     - echo `file_id` and `nonce`
     - aim to answer in under 200 ms for a 100 MB file
5. **Demo switches** (CONTRACT §9):
   - `offline` / `online` (any network: AROM Host's Pause uses them)
   - `tamper`: overwrite one whole replica with random bytes; **keep the `.leaves` file**, so audits catch it
   - `bitrot`: flip 1 byte in ~2% of leaves
   - `wipe`
   - `tamper`, `bitrot` and `wipe` only while the coordinator's clock says `demo_mode: true`; otherwise 409 `NOT_DEMO_MODE` (CONTRACT-CHANGES #10)
6. **Status page `GET /`:**
   - Simple HTML with a 2 s meta refresh: name, owner, on/off (and why: schedule or forced), the schedule label, the next switch time, replicas, used/capacity.
   - Optionally show earnings from `GET /api/ledger/summary`.
7. **Logging:** to the console and `<data-dir>/provider.log`. One line per request and per state change.
8. **Phone (Termux) notes:** add a short section to this README:
   - `pkg install python`
   - copy `provider/`, `placement/` and `shared/` to the phone
   - run with `--device phone`; the phone finds its own Wi-Fi IP (#9)
   - keep the screen on

## Tests (`provider/test_provider.py`, unittest)
Start the agent on a free port against a **fake coordinator** (a tiny `http.server` that answers `/api/clock`, `/api/presets`, register and heartbeat). Then check:
- registration writes `provider.json`
- PUT + GET round trip
- a wrong sha256 → 400
- an audit proof verifies with `merkle.verify_proof`
- tamper → the next audit fails verification
- set the fake clock outside the schedule → 503 and no heartbeats; back inside → 200 again
- the wrong token → 401

## Definition of done
CONTRACT §17, plus:
- runs with **zero pip packages**
- three agents on ports 9001–9003 can run side by side from ROOT

## Status (built 3 Dec 2026)
- **Works:**
  - **Account creation:** interactive questions, or `--yes` with flags. Usage hours can be a preset, custom hours, or `text:` plain words (falls back cleanly on 501).
  - **CONTRACT §9 endpoints:** PUT streams to `.tmp` while hashing and computing leaf hashes; there's an idempotent re-PUT, `507` when full, and audits read leaf bytes from the `.bz1` file.
  - **Demo switches:** offline/online, tamper (keeps the `.leaves` sidecar), bit rot, wipe.
  - **Behaviour:** heartbeats only while on; 503 `OFFLINE` while off; an HTML status page; logs to the console and `<data-dir>/provider.log`.
  - **Zero pip packages:** imports only `placement` and `shared`.
- **Additions:**
  - Each file's Merkle tree is built once and cached (last 8 files), so audits on big files are fast.
  - A heartbeat goes out the moment the device switches on (CONTRACT-CHANGES #4).
  - `--insecure-tls` accepts the coordinator's self-signed certificate (`run.py --https`).
  - `--heartbeat-s` sets the heartbeat interval.
- **How to run:** `python -m provider --coordinator http://<C-ip>:8000 --port 9001 --data-dir data/providers/p1`. It asks the questions the first time and reuses `provider.json` after that. `--exit` leaves the network gracefully.
- **Changing hours or space (10 Dec):** restart the agent with a new `--schedule` or `--capacity-gb`.
  - New hours go to the network first, through the existing `PUT /api/providers/{id}/schedule` with the host's token. They're saved in `provider.json` only if the network accepts them; otherwise the old hours stay and the agent prints why (network down, invalid hours).
  - New space is saved in `provider.json` and reported by the next heartbeat. It's refused if it's below what's already stored.
  - Before 10 Dec a restart silently ignored both flags. AROM Host's "Apply" restart relies on this.
- **Phone (Termux):**
  - `pkg install python`
  - copy `provider/`, `placement/` and `shared/` to the phone
  - run with `--device phone`. Its Wi-Fi IP is found and kept current by itself (#9).
  - keep the screen on (or `termux-wake-lock`)
- **A new address (12 Dec, CONTRACT-CHANGES #9):** a Wi-Fi router can give the device a new IP. Before each heartbeat the agent works out where it is and sends it as `url`. The coordinator moves the host to it, and owners' location records follow.
  - **`auto` (the default):** re-checked every heartbeat. It needs no internet.
  - **An IP or name:** stays pinned. It's still sent, so a restart with a new value or a new `--port` moves the host too.
  - **`provider.json`:** keeps the `url` and `port` the coordinator confirmed. `/health` and the status page show the address.
- **Internet hardening (13 Dec, CONTRACT-CHANGES #10):**
  - **I1:** the clock sync keeps `demo_mode` from `GET /api/clock` (`Agent.demo_mode`: `None` until the network says). `tamper`, `bitrot` and `wipe` answer 409 `NOT_DEMO_MODE` unless it's `True`. `offline`/`online` still work everywhere.
  - **I3:** if env `BZ_NETWORK_KEY` is set, registration sends it as `X-Network-Key`. It's never a flag and never saved in `provider.json`. On 403 `BAD_NETWORK_KEY` the agent exits with "set BZ_NETWORK_KEY".
- **How to test:** `python -m unittest discover -s provider -p "test_*.py"`. 18 tests against a fake coordinator, all passing (13 Dec). `tests/address_test.py` checks a real move end to end.

### Integration note (3 Dec): hosts store only encrypted containers
A host refuses any upload that isn't a BZ1 container whose length matches its header (`400 BAD_CONTAINER`). So a raw program, script or plain file can never be stored on a host. Copies are named only `<32 hex>.bz1`; the host never opens, renames or runs them. Covered by `test_refuses_anything_but_encrypted_containers` and `tests/safety_test.py`.

### Integration note (4 Dec): owner read key
If a PUT carries X-Read-Hash, the host keeps it as <id>.read. Then GET /replicas/{id} with X-Read-Key (whose sha256 matches) serves the copy to its owner without the coordinator: still only while the host is on, 403 for a wrong key. Deleted with the copy. See CONTRACT-CHANGES #5.
