# What to build for mobile (Android)

Written 6 Dec 2026. Hack With Hyderabad 4.0 is on **18 Dec 2026**, 12 days away.

## Where things stand
| Part | On a phone today |
|---|---|
| Phone look (Duet layout, drag-able glass pill bar, bottom sheets) | ✅ built, in the CSS of both apps |
| AROM Android project (`bz-app\src-tauri\gen\android`) | ✅ generated, never shipped against the real network |
| AROM Host Android project | ❌ not generated (`npx tauri android init` needed) |
| Network (coordinator) | stays on laptop 1. Phones never run it |
| Host agent | Python (`python -m provider`). **Can't run inside an Android app** |
| Desktop-only Rust (DPAPI remember, Local page, start network/agent, `disk_space`) | Windows only. Breaks or does nothing on Android |

**The trap:** the apps treat "inside Tauri" as "on the desktop" (`window.__TAURI__`). On Android that's also true, so desktop-only pages and buttons would show and fail. **Fix this first** (A1).

---

## A. AROM on the phone (requester): build first
Highest demo value: "upload from my phone, download on my laptop".

### A1. Tell phone from desktop (must)
- [ ] Add `isDesktop` (e.g. a `platform()` Rust command or `@tauri-apps/plugin-os`; the plugin needs your OK, it's a new package)
- [ ] Use `isDesktop`, not `tauri`, for: Local page, `stayOn()`, `netAutoStart`, "start network here", `disk_space`
- [ ] Hide "Start the network on this laptop" on phones

### A2. Reach the network (must)
- [ ] Android blocks plain `http://` by default → allow cleartext for the LAN (`usesCleartextTraffic` / network security config), or use the HTTPS LAN mode
- [ ] Webview origin is `http://tauri.localhost` → coordinator and hosts must allow it in CORS (the agent already sends CORS; check the coordinator)
- [ ] Network address field on sign-in (no `localhost` default on a phone): `http://192.168.29.96:8000`
- [ ] Phone and laptops on the same Wi-Fi

### A3. Sign in and stay signed in (must)
- [ ] Same flow: keys derived on the phone (PBKDF2 600k; check it's not too slow, show progress)
- [ ] Stay signed in: seal `{name, auth key, enc key}` with **Android Keystore** instead of DPAPI (needs a small Kotlin plugin or a crate → your OK). Until then: sign in each time
- [ ] Never store the password

### A4. Upload (must)
- [ ] **+** button → Android file picker (webview `<input type=file>` works; check big files)
- [ ] Encrypt in chunks on the phone (memory: phones have less; test a 100 MB+ file)
- [ ] Progress + cancel; keep the screen awake during upload

### A5. Download and "Local" on the phone (should)
- [ ] Save downloads to the app's own folder (`AROM/<account>`), not `C:\…`
- [ ] Local page actions on phone: **Open**, **Share** (Android share sheet = "open with"), **Copy to Downloads**, **Delete**. No "Show in folder" / "Properties"
- [ ] Needs a small Kotlin plugin for open/share (FileProvider) → your OK

### A6. Nice to have
- [ ] Auto-backup of a phone folder (Storage Access Framework plugin)
- [ ] Notifications when an upload/download finishes (Tauri notification plugin already used)
- [ ] Recovery kit: save/share the file on the phone

---

## B. AROM Host on the phone: phone as a storage host
Pick **one** way to run the host agent:

| Option | Work | Good for demo? | Notes |
|---|---|---|---|
| **B-1 Termux** (Python in Termux, app only shows status) | small | ✅ quick | already in SCOPE as the stretch. Needs Termux installed by hand |
| **B-2 Agent rewritten in Rust inside the app** | big (2–4 days) | ✅✅ real app | same endpoints as `provider/agent.py`; needs an HTTP server (std-only or a crate → your OK) |
| B-3 Phone as status viewer only (agent on a laptop) | tiny | ⚠️ weak | just reads `/health` of a laptop host |

**Recommendation:** B-1 for the hackathon, B-2 after.

### B0. Common to every option
- [ ] `npx tauri android init` for bz-host; keep the 16 KB page-size flag in `build.rs`
- [ ] `isDesktop` split, same as A1 (hide "Start hosting on this device" folder/Python fields on phones)
- [ ] Host agent sheet on phone: **Network address** + **Agent address** only

### B1. What the agent must do (B-2, matching `provider/agent.py`)
- [ ] Register once → keep `provider.json` (id, token, port) in app storage
- [ ] HTTP server on the phone's Wi-Fi IP:
  - `GET /health` · `GET /` 
  - `PUT /replicas/{id}` (accept **BZ1 only**), `GET /replicas/{id}`, `DELETE /replicas/{id}`
  - `POST /audit` (spot-check proof)
- [ ] Heartbeat to the coordinator every ~3 s; clock sync
- [ ] Follow its hours: offline outside them
- [ ] Advertise the phone's Wi-Fi IP (it changes: re-send on change)

### B2. Android rules for a host (must for B-2)
- [ ] **Foreground service** with a permanent notification ("AROM Host is keeping 3 pieces") or Android kills it in minutes → Kotlin plugin
- [ ] Real **Wi-Fi only** and **charger only** checks (default ON for phones)
- [ ] Battery-optimisation exemption prompt
- [ ] Storage in app-private storage; real free space from Android, offer up to 90%
- [ ] "Start when the phone turns on" = boot receiver (later)

### B3. Phone defaults (already decided)
- [ ] Device type **phone** → Wi-Fi only ✅, charger only ✅
- [ ] Hours: suggest night hours (complements laptops' day hours)

---

## C. Build, install, test
- [ ] Build: `npx tauri android build --apk --debug --target aarch64` (test phone is arm64)
- [ ] Install: `adb install -r …\app-universal-debug.apk`
- [ ] Reset: `adb shell pm clear com.backslashzero.requester`
- [ ] Test 1: phone uploads a photo → laptop downloads it, same bytes
- [ ] Test 2: laptop uploads → phone downloads → Open / Share works
- [ ] Test 3: turn laptop 2 off → phone still downloads (other copies)
- [ ] Test 4 (B): phone host receives a piece, passes an audit, network shows it `active`

## D. Your decisions needed
| # | Decision | Options |
|---|---|---|
| 1 | Phone host approach | B-1 Termux / B-2 Rust agent / B-3 viewer only |
| 2 | New packages/plugins | os plugin · Keystore · FileProvider/share · foreground service |
| 3 | Plain http on the LAN or HTTPS mode | http (simpler) / https (already built) |
| 4 | Order | A then B (recommended) / B first |

## Suggested order (12 days)
1. A1 + A2 (phone can reach the network) — 1 day
2. A3 + A4 (sign in, upload) — 1–2 days
3. A5 (download, Local, share) — 1 day
4. B-1 Termux host + B0 — 1 day
5. Test C, fix, rehearse the demo — rest
6. B-2 Rust agent only if time is left
