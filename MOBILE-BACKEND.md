# Backend changes for mobile

Written 6 Dec 2026. This is the backend side of [MOBILE-BUILD.md](MOBILE-BUILD.md), checked against the code as it is now.

**Short version:** the network on laptop 1 already works for phones, so **nothing must change for a phone to use AROM**. For a phone to be a host, two backend changes are needed: an updatable host address (B1) and resumable uploads (B2). The rest is optional.

## What already works (no change)
| Need | Status | Where |
|---|---|---|
| Phone app can call the network (CORS) | ✅ coordinator allows any origin | `coordinator/app.py:46` |
| Phone can read pieces straight from hosts (network down) | ✅ hosts allow GET from any origin | `provider/agent.py:348` |
| Sign-in without sending the password | ✅ salt → keys derived on the device → login | `routes_users.py` |
| Upload / list / download / delete | ✅ `PUT/GET/DELETE /api/files…` | `routes_files.py` |
| Device type `phone` | ✅ accepted at host registration | `routes_providers.py:21` |
| Host program has no pip packages | ✅ standard library only (+ `placement`, also stdlib) | runs in **Termux** with just `pkg install python` |
| HTTPS on the LAN | ✅ `--ssl-certfile/--ssl-keyfile` | `coordinator/__main__.py` |

## Phone-side settings (not backend code)
- [ ] Run the network with `--lan` (listens on the Wi-Fi, not only `127.0.0.1`)
- [ ] Phone app: allow plain `http://` to the LAN, **or** use the HTTPS mode with a certificate the phone trusts
- [ ] Windows Firewall on laptop 1: allow port 8000 on **private** networks

---

## Changes, by priority

### B1. Host address can change (must, for phone hosts) · **Built: CONTRACT-CHANGES #9 (12 Dec 2026)**
**Problem:** a host's address is set once, at registration. A heartbeat only updates `used_bytes` / `capacity_bytes` (`routes_providers.py:82`). Phones change IP often (Wi-Fi reconnect, hotspot), so the network keeps sending to a dead address.
- [x] Heartbeat accepts an optional `url`; the coordinator validates it and updates `providers.url`. Register and heartbeat share one rule: `http(s)://host:port` only. There's no LAN-only rule, since register never had one.
- [x] The host program sends its current Wi-Fi IP in each heartbeat. `--advertise-host auto` is now the default.
- [x] Event: `provider.moved`, and the coordinator log line "host X moved to <url>". Owners' location records get the new address through `/api/location-changes`, and AROM refreshes at once.
- [x] Test: `tests/address_test.py` (10 checks). A host registered at A comes back at B; downloads work through the coordinator and straight from the host.
- [x] Recorded in CONTRACT-CHANGES as **#9** (#7 and #8 went to email verification and sign-in privacy).

### B2. Resumable upload (should; must for files over ~20 MB from phones)
**Problem:** an upload is one `PUT /api/files/{id}`. If the phone's Wi-Fi drops, it starts over, and the phone has to hold the whole encrypted file (max 100 MB, `config.json: max_file_mb`).
- [ ] `POST /api/files/{id}/uploads` → upload id
- [ ] `PUT /api/files/{id}/uploads/{uid}/{n}` for each chunk (1 MB chunks, the same size the encryption uses)
- [ ] `GET …/uploads/{uid}` → which chunks have arrived
- [ ] `POST …/uploads/{uid}/done` with `X-SHA256` → same checks and fan-out as today's PUT
- [ ] Unfinished uploads are deleted after 1 h
- [ ] Keep the old single PUT for laptops

### B3. Fairer rules for phone hosts (should)
**Problem:** a phone set to Wi-Fi-only or charger-only drops out during its hours and gets the full penalty.
- [ ] Optional: place only **one** of a file's 3 copies on a phone
- [ ] Optional: a softer missed-hours penalty for `device_type = phone`
- [ ] Optional: the heartbeat carries `reason: "no-charger" | "no-wifi"`, so the dashboard can show why

### B4. Lighter requests for phones (nice)
- [ ] `GET /api/files?since=<time>` → only what changed (less data on mobile)
- [ ] Smaller `/health` reply option for the phone host's status screen

### B5. Phone host in Termux (for the hackathon)
No code change. Steps, written as a kit:
- [ ] `pkg install python` in Termux
- [ ] Copy `provider/` + `placement/` (from `bz-host-kit.zip`) to the phone
- [ ] Run: `python -m provider --coordinator http://192.168.29.96:8000 --port 9010 --data-dir ~/arom --name Phone-1 --device phone --capacity-gb 5 --schedule night --yes`
- [ ] `termux-wake-lock` so Android doesn't stop it
- [x] With B1 (#9) the phone finds its own Wi-Fi IP and sends it in each heartbeat, so a new IP needs no re-run. Add `--advertise-host <IP>` only to pin one address.

### B6. Host program in Rust inside the app (only if you choose option B-2)
Same behaviour as `provider/agent.py`:
- [ ] `GET /`, `GET /health`, `PUT/GET/DELETE /replicas/{id}` (BZ1 only), `POST /audit`
- [ ] Register once → `provider.json`; heartbeat every 3 s; clock sync; follow its hours
- [ ] Must pass the same tests as the Python host (`provider/test_provider.py` against both)

---

## Tests to add
| Test | Checks |
|---|---|
| Address change | B1: after a heartbeat with a new url, downloads use it |
| Resume upload | B2: stop at chunk 40 of 80, resume, file round-trips with the same SHA-256 |
| Abandoned upload | B2: unfinished upload removed after 1 h |
| Phone placement | B3: at most 1 of 3 copies on phones |
| Termux host | B5: a phone host registers, receives a piece, passes an audit |

## Your decisions
| # | Decision | Options |
|---|---|---|
| 1 | Build B1 now? | yes (needed for any phone host) / skip, use Termux with fixed IP |
| 2 | Build B2 now? | yes / later, keep phone files small |
| 3 | B3 phone rules | one copy per file on phones / softer penalty / both / none |
| 4 | Phone host | Termux (B5) / Rust (B6) |

**Suggested order:** B1 → B5 (Termux demo) → B2 → B3. Skip B4 and B6 for the hackathon.
