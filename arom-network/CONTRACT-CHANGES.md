# CONTRACT-CHANGES (append only)

> Agreed deviations from and additions to `CONTRACT.md`. Entries here override the contract text. Add new entries at the bottom and never edit old ones.

---

## #1 · Device A keeps a location record (additive) · 2 Dec 2026

**Asked by:** the team owner.

**Rule:** the user's device (A) must **always** keep a local record of where each of its files is stored: which host device holds each copy, and that host's address.

**API change (additive):** each object in `FileInfo.holders` (CONTRACT §8) gains two fields, copied from the provider's row:
- `device_type`: e.g. `"desktop"`, `"laptop"`, `"phone"`
- `url`: the host's LAN address, e.g. `"http://192.168.1.23:9001"`

No field is renamed or removed. The receipt format (§14) is **unchanged**: it still lists only `provider_id`s.

**What device A stores** (web app: `localStorage["bz-locations"]`; same key in the `bz-app` front-end):
```json
{"<file_id>": {"updated": "<real time, ISO UTC>",
               "holders": [{"provider_id","name","device_type","url","replica_status"}]}}
```
- **Write it** every time A receives a `FileInfo`: upload response, `GET /api/files`, `GET /api/files/{id}`.
- **Refresh it** when copies move: on the `repair.done`, `replica.stored` or `file.status` events for that file, call `GET /api/files/{id}` and overwrite the record. Also refresh all files on app start or login.
- **Remove it** when the user deletes the file.
- **On screen,** show the host's device name (e.g. "Lab-PC-A") and type, not the raw address. The `url` stays in the saved record only.

**Privacy:** unchanged. Host addresses were already public through `GET /api/providers`. The record holds no keys, no file contents and no real file names (it's keyed by `file_id`).

**Limitation (not changed by this entry):** the address alone doesn't let A fetch directly from a host, because host data endpoints need the host's `X-Provider-Token`. Direct download from hosts when the coordinator is down would be a new design touching auth (🔴 RED).

**Owners:** 01 (`coordinator/views.py` adds the fields) · 06 web app and `D:\Claude\bz-app` (store the record).

---

## #2 · Location changes while the user is away + reload on reconnect (additive) · 2 Dec 2026

**Asked by:** the team owner.

**Why:** a copy can move (repair, graceful exit) while the user's device is offline or its live connection has dropped. Repairs must **never wait** for the user. Instead, the coordinator keeps the list of changes, and the device collects it when it's back.

**Rules:**
- The **coordinator is the source of truth.** Device A's location record (#1) is a copy that catches up.
- Repairs happen straight away. The coordinator never contacts the user's device, and hosts never contact users. The device always asks.
- Device A saves its location record **first**, and **only then** moves its "last checked" marker forward. If the app closes in between, the next check simply fetches the same changes again (safe to repeat).

**API change 1: new endpoint** (CONTRACT §8, Files):

`GET /api/location-changes?since=<event id>` (U)
```json
{"last_id": 1234,
 "changes": [{"id":1201,"type":"repair.done","sim_time":"…","real_time":"…","data":{…}}],
 "files": [FileInfo],
 "more": false}
```
- **`changes`:** rows from the `events` table with `id > since`, of type `repair.started`, `repair.done`, `replica.stored`, `replica.failed` or `file.status`, whose `data.file_id` belongs to this user and isn't deleted. Oldest first, at most 500 (`more: true` means call again with `since = last_id`). `data` is exactly the §10 shape.
- **`files`:** the **current** `FileInfo` (with #1's `url`/`device_type`) of each file that appears in `changes`.
- **`last_id`:** the highest event id the server looked at (the newest event id overall when there are no changes). Without `since` (first run), it returns `changes: []`, `files: []` and the current `last_id`, so the device can start its marker.
- 401 without a valid token. It never returns other users' files.

**API change 2: event ids on the live stream** (CONTRACT §10): every SSE message gains an `id: <events.id>` line before `event:`. Browsers send it back as `Last-Event-ID` when they reconnect. The data shape is unchanged.

**What device A does:**
1. **Stores** `localStorage["bz-locations-since"]` = the last event id it has applied (next to `bz-locations` from #1).
2. **Catches up** at app start, after login, and **whenever the live connection reopens after a drop** (the EventSource `open` that follows an `error`, or the app coming back online). It calls `GET /api/location-changes?since=<saved id>`, repeating while `more` is true.
3. **Applies:** overwrites each returned file's record from `files`, saves `bz-locations`, then saves `last_id` as the new `bz-locations-since`.
4. **Tells the user** with one "While you were away" notification when any change moved a copy, e.g. "Report.pdf moved from Lab-PC-A to Old-Phone-F". It uses device names, never raw addresses, and decrypts file names locally.
5. **While connected,** live `repair.done` / `replica.stored` / `file.status` events update the record as in #1 **and** move `bz-locations-since` forward to that event's id.

**Privacy:** unchanged. The endpoint returns only the caller's own files and data the user could already see.

**Owners:** 01 (endpoint + SSE `id:` line, in `coordinator/routes_files.py` and `coordinator/events.py`) · 06 web app and `D:\Claude\bz-app` (catch-up, marker, notification).

---

## #3 · Coordinator status endpoint + SSE resume (additive) · 2 Dec 2026

**Module:** 01.

- **New endpoint `GET /api/status`** (no auth): `{"name","modules":{"placement","integrity","ledger","merkle","ai_availability"},"demo_mode","clock"}`. Each module flag is `true` when the real module is loaded and `false` when the coordinator is using its fallback. Useful for the launcher, the dashboard and debugging.
- **SSE resume:** when `GET /api/events` receives `Last-Event-ID` (or `?last_event_id=`), it replays the events **after** that id (up to 500) instead of the last 50. A fresh connection still gets the last 50.
- **API docs** are served at `/api/docs`.
- **Static pages** are mounted only when the folder has an `index.html` (`webapp/`, `dashboard/`). Until the web app exists, `GET /` returns a small JSON note instead of a 404.

---

## #4 · Fair shift hand-overs (behaviour fixes, no API change) · 3 Dec 2026

**Modules:** 01, 03, 04. Found by module 10's drills at clock speed 3600. Each fix protects the rule "a host that is off during its declared off-hours is never penalised" (CONTRACT §6).

- **Wake-up grace (01, `provider_status`):** when a host's shift starts, it gets `liveness.grace_s` real seconds to send its first heartbeat before it can be `offline_unexpected`. This is what §6 already says. Before the fix, §7's derived status made every host "unexpected" at the first second of its shift.
- **Quick off (01, `online_now`):** a host that is **off by its schedule** counts as not online once its heartbeats stop for just over two intervals (`2 × heartbeat_interval_s + 1` s), instead of the full `grace_s`. Scheduled-on hosts still get the full `grace_s`.
- **No answer while off by schedule (03):** if an audit or a verify gets no answer and the coordinator's schedule says the host is off (or at its edge), nothing is recorded. Verify reports it as `offline_expected`.
- **Re-staging (03):** shift hosts may never be on at the same time (morning 06–14 and night 22–06). While a file has `pending` copies and fewer than `replicas` stored, the coordinator keeps a staging copy, fetched from any good holder, so a repair or late delivery can finish later. It is deleted again once all copies are stored. `files.in_staging` is set back to 1 meanwhile.
- **Downloads at hand-over (03):** `fetch_replica` also tries stored holders whose schedule says "on" but whose first heartbeat hasn't arrived yet.
- **Immediate heartbeat (04):** a host sends a heartbeat the moment it switches on (shift start, or demo `online`), and re-checks its schedule every 0.25 s.

---

## #5 · Hosts store only containers; owner reads without the coordinator; recovery kit; real-time check · 4 Dec 2026

**Modules:** 01, 03, 04, 05, 10. Additive: old clients and hosts keep working.

- **Hosts refuse anything but a BZ1 container (04):** `PUT /replicas/{id}` returns `400 BAD_CONTAINER` unless the body has the BZ1 magic, version 1, and a length that matches its header (`32 + chunks × 28 + plain_len`). A raw program, script or plain file can never be stored on a host.
- **Owner's read key (05):** `read_key = HKDF(file_key, info "bz/read/v1")`, and `read_hash = hex(sha256(read_key))`.
  - Python: `bz_reference.read_key` / `read_hash`.
  - JS: `readKeyHex` / `readHashHex`.
- **Upload (01):** the optional header `X-Read-Hash: <64 hex>` is stored in the new column `files.read_hash`. Old databases get the column automatically.
- **Delivery (03):** every `PUT /replicas/{id}` to a host carries `X-Read-Hash` when the file has one. The host keeps it as `<id>.read`, next to `<id>.bz1` and `<id>.leaves`, and deletes it with the copy.
- **Direct read (04):**
  - **The new rule:** `GET /replicas/{id}` with `X-Read-Key: <64 hex>` is allowed when `sha256(key)` matches `<id>.read`. That lets the owner fetch the ciphertext straight from a host when the coordinator is down.
  - **Unchanged:** the host still only answers while it is on. A wrong key gets `403`, and no key and no token gets `401`.
  - **Risk if a read key leaks:** it gives only ciphertext, which needs the owner's file key to decrypt.
- **Location record (device A):** each file's entry now also keeps `enc_name` and `sha256`, so a direct download can be named and checked without the coordinator.
  - `bzcli download` falls back to direct reads automatically when the coordinator is unreachable; `--direct` forces it.
  - `bzcli` saves the user's salt at login, so keys can be derived offline.
- **Recovery kit (bzcli):**
  - `bzcli recovery-kit` saves `{name, salt, auth_key_b64, enc_key_b64}` to a file. That file is a full key: keep it offline.
  - `bzcli recover <kit>` logs in with it, with no password needed.
  - Without a kit, a forgotten password still means the files can't be decrypted. That's by design.
- **Real-time mode:** `"demo_mode": false` in `config.json` runs the clock at real IST time, speed 1. `tests/realtime_test.py` checks it.
- **HTTPS on the LAN:** `tests/https_test.py` checks it: a self-signed certificate on the LAN IP, hosts using `--insecure-tls`, `bzcli --insecure`, and plain HTTP refused.
  - Coordinator↔host traffic and direct owner reads stay plain HTTP. The data is ciphertext either way, but a host's provider token could be sniffed on the LAN.

## #6 · Front ends wired to the network · 4 Dec 2026

**Modules:** 04, 05, 06 (bz-app), 08 (bz-host). Additive: old clients and hosts keep working.

- **Host CORS (04):** every agent response carries `Access-Control-Allow-Origin: *` (headers `X-Read-Key, Content-Type`; methods `GET, OPTIONS`), and `OPTIONS` returns 204. This lets the requester app read replicas directly with `X-Read-Key` and the host app read `/health`. Writes still need `X-Provider-Token`, which browsers never have.
- **Recovery kit in the browser (05):**
  - `deriveUserKeys(pw, salt, iterations, { exportEnc: true })` also returns `encKeyB64`, used only to build the kit.
  - `importEncKey(b64)` turns a kit back into the key.
  - The kit JSON is the same as `bzcli recovery-kit`, so either kit works in either client (checked: a browser kit opened browser-uploaded files in `bzcli`).
- **Requester app (bz-app):** account name = email (lowercased).
  - **Kept on the device:** the session token, salt and `authCheck = sha256(auth_key_b64)` are saved in `bz-req`, so the app can be unlocked offline. The encryption key is never saved.
  - **Location record:** `bz-locations`, and `bz-locations-since` (a `/api/location-changes` bookmark).
  - **Live updates:** SSE `/api/events` triggers a catch-up.
- **Host app (bz-host):** links to the agent on the same device (`/health`) and the network's `/api/providers` entry.
  - **Not done:** hours changes need an agent restart, because the app doesn't hold the provider token.
  - **Pause:** uses the demo switch, so it works on demo networks only.
- **Gaps (no endpoint yet):**
  - **Delete account:** removes every file, but not the user row (name, salt, auth hash).
  - **Share links:** say "not connected".
  - **Withdraw / UPI:** still simulated.

## #7 · Email verification (additive, off by default) · 12 Dec 2026

**Modules:** 01 (coordinator), shared config, 06 (bz-app / AROM). Approved by the owner as D1 ("Yes, build D1"), with policy (a): accounts that already exist keep working and are only reminded; accounts made while verification is on must verify before uploading. Email is code-only: the email has no link.

- **Config:** a new `email` block in `config.json` (see CONTRACT.md §3). It's off by default, so nothing changes until the network's owner sets up a mail server.
  - `security` is `starttls` (587), `tls` (465) or `none`. Certificates are always checked; `ca_file` adds a LAN relay's own certificate. If STARTTLS isn't offered, the send fails: there's no fallback to plain text.
  - `none` is accepted only for a mail server on the same computer (a loopback address or `localhost`), so nothing crosses the network unencrypted.
  - The SMTP username and password come only from env `BZ_SMTP_USER` / `BZ_SMTP_PASSWORD`. `security: "none"` with either one set is refused, so a mail login is never sent in clear.
- **Tables (01):** `email_addr`, `email_tokens`, `email_attempts`. They're created on the next start, so no migration step is needed.
  - The D1 proposal called the last one `email_sends`. It was renamed because it also counts code tries.
  - Codes are stored only as `sha256(code)`. Client addresses are stored only as a keyed hash, and the key changes on every restart.
- **Endpoints (01, all need the user's session):**
  - `GET /api/users/me` → `{user_id, name, email_verified, email_hint, email_required, email_service}`.
  - `POST /api/users/email/start {"email"}` → 202 `{resend_after_s, expires_in_s}`.
  - `POST /api/users/email/verify {"code"}` → `{email_verified: true, email_hint}`.
- **Upload (01):** `POST /api/files` returns 403 `EMAIL_NOT_VERIFIED` only when verification is on, the account was made while it was on, and its email isn't verified yet. Downloads, deletes, direct reads and logins are never blocked.
- **Error codes:** `BAD_CODE` (400) and `EMAIL_UNAVAILABLE` (503) were in the D1 text. Two more were needed to enforce what was approved:
  - `RATE_LIMITED` (429, with `retry_after_s`) for the limits.
  - `EMAIL_NOT_VERIFIED` (403) for the upload rule.
- **Codes:**
  - 10 characters from `ABCDEFGHJKLMNPQRSTUVWXYZ23456789` (50 bits), shown as `ABCDE-FGHJK`. Spaces, dashes and lower case are accepted.
  - A code works once, for 30 minutes. It stops working after 5 wrong tries, or when a newer code is sent. A newer code replaces the old one only once it has actually been sent.
- **Limits:** a 60 s wait between sends. Per hour:
  - sends: 5 per account, 20 per device;
  - code tries: 20 per account, 60 per device.
- **No account enumeration through these endpoints:** `/start` gives the same 202 whether or not another account already verified the address. That address's inbox gets a "someone tried to use this address" email instead of a code. A 409 `EXISTS` only reaches someone who holds a valid code for that address.
- **Never:** email can't reset a password or recover keys. Emails, codes and SMTP credentials aren't logged (errors log only the exception's class). No link is built from the Host header, because the email has no link at all.
- **Offline:** sending and checking a code need the coordinator and its mail server. A verified account stays verified across restarts. With the mail server down, new codes fail with 503, but every account can still log in, upload (if it's verified or older), download and read directly.
- **AROM (06):**
  - Sign-up asks for the real code when the network checks emails. Otherwise it says the network doesn't check them.
  - Profile shows the network's answer ("✓ Email verified" was hard-coded before) and opens a verify sheet.
  - Storage and Home show a banner while the email isn't verified.
  - Uploads are stopped in the app with the verify sheet when the network requires it.
  - The demo makes no email calls and says so.
  - Company sign-up and parental consent still use on-screen demo codes, now labelled as demo. Before, they said a code had been emailed.
- **Rollback:** set `email.enabled` to false and restart. The upload rule stops at once and nobody is locked out. To remove the data too: `DROP TABLE email_addr; DROP TABLE email_tokens; DROP TABLE email_attempts;`.
- **Still open, not part of this change:**
  - **D2:** `GET /api/users/salt` (404) and `POST /api/users/register` (409) still show whether an account exists.
  - **D7 (new):** `GET /api/network` (`files[].owner_name`) and `GET /api/ledger/summary` (`users[].name`) need no login and show account names. In AROM a name is the email address, so any device on the LAN can list users' emails.

## #8 · Sign-in and public views stop revealing accounts (changes two responses) · 12 Dec 2026

**Modules:** 01 (coordinator), 07 (ledger: one memo line), shared (new `shared/privacy.py`), `tests/bzcli.py`. Approved by the owner as D2 (b) + D7 (b) from `LAN-MVP-AUDIT.md` §5 ("Yes, build #8"). This is a RED change, because two responses change.

- **D2 (b): `GET /api/users/salt` no longer says whether an account exists.**
  - **Before:** 404 `NOT_FOUND` for a name with no account.
  - **Now:** 200 `{"salt"}` with a stand-in, `base64(HMAC-SHA256(key, "bz/fake-salt/v1\0" + name)[:16])`.
    - It has the same shape as the clients' real salts (16 bytes).
    - It's the same on every call and after restarts.
    - The key is 32 random bytes per network, made on first start and kept in `coordinator_meta.fake_salt_key`. It's never sent anywhere.
  - **Sign-in:** with an unknown name, it now fails at login with the same 401 `UNAUTHORIZED` "wrong name or password" as a wrong password. Both cases do the same work.
  - **Bad names:** an empty name, or one over 64 characters, gets 400. No account can have one.
  - **Still reveals:**
    - `POST /api/users/register` still answers 409 `EXISTS` for a taken name, because sign-up has to tell the person to sign in instead.
    - Someone who checks the same address before and after it signs up sees its salt change.
- **D7 (b): account names are masked wherever no login is needed.** A name looks like `a***@example.com`, or `a***` for a plain name. Field names and types are unchanged; only the values are masked.
  - `GET /api/network`: `files[].owner_name`.
  - `GET /api/ledger/summary`: `users[].name`. `ledger.summary(ctx)` itself still gives internal callers the real names.
  - **The live event stream, found while building:** `GET /api/events` needs no login either, and it carried names too.
    - Each hourly `ledger.entry` memo for a user started with the full account name.
    - The stream replays stored events, up to 500 at a time from any `Last-Event-ID`, so all of history could be read.
    - New memos now use the masked name.
    - Events stored before #8 are rewritten once, at the next start. Only the name at the start of user memos changes; amounts and everything else stay. This is recorded as `coordinator_meta.event_names_masked`. Laptop 1's database has 3,715 such events.
  - **Unchanged:** host names and host owners' names (`providers[]`). Hosts choose them to be shown on the network.
- **Clients:**
  - **AROM:** no change needed. It doesn't read these endpoints, and it already shows one message for a failed sign-in.
  - **`bzcli signup/login`:** now exits with "wrong name or password" or "the name … is taken" instead of a traceback.
- **New table:** `coordinator_meta(key, value)`, created on the next start.
- **Rollback:**
  - Restore the previous `routes_users.py`, `views.py`, `routes_system.py`, `db.py` and `ledger/__init__.py`.
  - `coordinator_meta` can stay or be dropped.
  - Names masked in old event memos can't be restored. That's intended; the real names are still in `users`.
- **Tests:**
  - `TestPrivacy` (4 tests) in `coordinator/test_coordinator.py`.
  - The old "unknown name → 404" check now expects 200.

## #9 · A host can change its address (additive, plus one stricter check) · 12 Dec 2026

**Modules:** 01 (coordinator), 04 (provider agent), AROM (one event), AROM Host (one hint), `tests/`. Approved by the owner as D4 from `LAN-MVP-AUDIT.md` §5 ("Yes, build D4"). This is `MOBILE-BACKEND.md` B1.

- **Why:** a host's address was set once, when it registered. A Wi-Fi router (DHCP) can give a laptop or phone a new IP, and then the network kept sending copies, checks and downloads to a dead address.
- **Heartbeat:** `POST /api/providers/{id}/heartbeat` takes an optional `"url"`.
  - It uses the same rule as register: `http(s)://host:port`, with no user, password, path, query or fragment. A trailing `/` is dropped.
  - A bad `url` gets 400 `BAD_REQUEST`, and nothing from that heartbeat is recorded.
  - A different `url` replaces `providers.url`. The coordinator logs "host X moved to Y (was Z)" and emits `provider.moved` `{"provider_id","name","url","previous_url"}`.
  - The answer adds `"url"`: the address the network now uses.
  - Only the host itself can do this, because the heartbeat needs its token. A wrong token gets 401.
- **Register:** the `url` check is now that same rule.
  - **Before:** it only checked that the url started with `http://` or `https://`.
  - **Now:** a url with no port, or with a path, query, fragment or user, gets 400.
  - Hosts already registered are not touched.
- **Owners' location records:** `GET /api/location-changes` also returns `provider.moved` for a host that holds one of the caller's files. `files` then lists those files with the host's new address, so a direct download (coordinator off) still finds the host.
  - **AROM:** listens for `provider.moved` and refreshes its records at once. The activity list says "<host> has a new address on the network. Your copies there are fine."
  - **`bzcli`:** no change needed. It already saves every `files` entry it gets.
- **Host agent:** `--advertise-host` now defaults to `auto`.
  - **Auto:** the IPv4 address this device uses to reach the coordinator, checked again before every heartbeat. It needs no internet.
  - **Coordinator on the same device:** auto uses this device's main network address instead of 127.0.0.1, so phones on the Wi-Fi can still reach it.
  - **Before, with no flag:** the host used the address of its route to the internet, once, at registration.
  - **An IP or name given with `--advertise-host`:** it stays pinned. It's still sent in each heartbeat, so a restart with a new value (or a new `--port`) moves the host too. Before, a restart with a new value was ignored.
  - **`provider.json`:** keeps `url` and `port` in step with what the coordinator confirmed.
  - **`/health` and the status page:** show the address (`url`, additive).
- **Not changed:**
  - **No LAN-only rule:** a host can name any address, exactly as at registration. The coordinator only sends it host requests (copies, checks), as before. A wrong address only makes that host fail its own checks.
  - **The coordinator's own address:** if laptop 1 gets a new IP, every device still has to be pointed at the new one. That's a different problem.
- **Compatibility:**
  - Old hosts send no `url`; their address stays as registered.
  - A new host talking to an old coordinator: the extra field is ignored, and so is the missing `url` in the answer.
- **Rollback:** restore the previous `routes_providers.py`, `routes_files.py`, `provider/agent.py` and `provider/__main__.py`. The database needs no change. Moved hosts keep their latest address.
- **Tests:**
  - `TestHostAddress` (3 tests) in `coordinator/test_coordinator.py`.
  - 3 new tests in `provider/test_provider.py`.
  - New `tests/address_test.py`, 10 checks. A host comes back at a new address on its own, and downloads still work: through the coordinator, and straight from the host with the owner's updated record. Its old address is dead.

## #10 · Internet hardening: host demo guard, login limits, network key · 13 Dec 2026

**Modules:** 01 (coordinator), 04 (provider agent), shared config, `tests/`. Approved by the owner as I1 + I2 + I3 from `INTERNET-PLAN.md` §3 ("Yes, build it"), for the move from the LAN to the internet (the network on an Oracle Cloud VM). This is a RED change: one host answer changes (I1) and adding a host can need a key (I3). I2 is additive.

- **I1: a host refuses to damage its copies outside demo mode.**
  - **Why:** on the internet, anyone who learned a host's token could corrupt or delete its copies through `POST /demo/tamper|bitrot|wipe`. The coordinator already refused `/api/demo/*` in real mode (409 `NOT_DEMO_MODE`), but the host itself didn't.
  - **Coordinator:** `GET /api/clock` adds `"demo_mode": bool` (additive). Hosts already read it every 2 s.
  - **Host:** `POST /demo/tamper`, `/demo/bitrot` and `/demo/wipe` answer 409 `NOT_DEMO_MODE` unless the network's last clock answer said `demo_mode: true`. A host that hasn't reached the network yet, or talks to an older coordinator without the field, refuses them too.
  - **Not changed, on purpose:** `POST /demo/offline` and `/demo/online` still work on every network. The desktop AROM Host's Pause / Turn on button uses them, on real networks too (`LAN-MVP-AUDIT.md` C3). `INTERNET-PLAN.md` listed "offline" among the switches to block; blocking it would have broken Pause, so it was left out. They still need the host token, as before.
  - **Still possible with a stolen token:** `DELETE /replicas/{id}` (the coordinator's own delete). The host token stays the real secret, and in the Oracle setup the hosts' port is reachable only from inside the cloud network.
- **I2: login and sign-up limits.**
  - **Login:** after 10 wrong passwords for one account name, or 10 from one client address, within 15 minutes, `POST /api/users/login` for that name / from that address answers 429 `RATE_LIMITED` with `retry_after_s` until the oldest of those failures is 15 minutes old. This is checked before the password, so the right password is refused too while it lasts.
  - **Unknown names count exactly like real ones**, with the same messages, so the limit doesn't show which accounts exist (#8 still holds).
  - **A successful login** clears that name's failures.
  - **Sign-up:** at most 10 `POST /api/users/register` calls per client address per hour; the 11th gets 429 `RATE_LIMITED` with `retry_after_s`.
  - **Config:** new block `auth_limits` (`login_fails_per_name` 10, `login_fails_per_source` 10, `login_window_min` 15, `signups_per_source_per_hour` 10). `0` turns one limit off.
  - **Memory only:** nothing is written to disk. Names and addresses are kept as a keyed hash whose key changes on every restart, and a restart starts all counts again. At most 50,000 entries are kept.
  - **Known side effect:** someone who knows an account's name can keep it locked out by failing 10 times every 15 minutes. And everyone behind one address (a venue's Wi-Fi going out through one public IP) shares the per-address limits; raise them in `auth_limits` for an event.
- **I3: adding a host can need a network key.**
  - **Coordinator:** when env `BZ_NETWORK_KEY` is set, `POST /api/providers/register` needs header `X-Network-Key` with that value (compared in constant time). Missing or wrong: 403 `BAD_NETWORK_KEY`, checked before the body, so a stranger learns nothing else.
  - **Unset (the LAN default):** nothing changes. A network in real mode without a key logs a warning at start-up; a key under 24 characters logs one too.
  - **Only for adding a host:** heartbeats and every other host call still use the host's own token.
  - **Host agent:** sends `X-Network-Key` from its own env `BZ_NETWORK_KEY` when registering. It's never a command-line flag (so it doesn't show in the process list) and never saved in `provider.json`. A 403 ends with a plain message saying to set `BZ_NETWORK_KEY`.
  - **New error code:** `BAD_NETWORK_KEY` (403).
- **Compatibility:**
  - LAN and demo networks: no key, demo mode on, so every switch and every app works as before. The limits are far above what the demo and tests use.
  - AROM and AROM Host need no rebuild. AROM shows a 429's message like any other sign-in error.
  - A new host on an old coordinator: tamper, bitrot and wipe are refused (no `demo_mode` in its clock answer). Update both together.
- **Rollback:** restore the previous `coordinator/app.py`, `routes_users.py`, `routes_providers.py`, `routes_system.py`, `shared/config.py`, `provider/agent.py` and `provider/__main__.py`, and delete `coordinator/auth_limits.py`. Or, without code changes: unset `BZ_NETWORK_KEY` (I3) and set every `auth_limits` value to 0 (I2). The database needs no change.
- **Tests:**
  - `coordinator/test_coordinator.py`: `TestDemoMode.test_clock_tells_hosts_the_mode`, `TestAuthLimits` (6 tests), `TestNetworkKey` (2 tests).
  - `provider/test_provider.py`: 3 new tests (damaging switches refused on a real network while Pause still works; refused until the network says demo; the key comes from env and is never saved). The fake coordinator's clock now says `demo_mode: true`, as a real demo network does.

## #11 · Relay hosts: hosts on any Wi-Fi or mobile data connect out to the network (additive) · 13 Dec 2026

**Modules:** 01 (coordinator), 04 (provider agent), `tests/`, the Echidna's Source host app (laptop + phone). Approved by the owner: "NO RESTRAINTS OF LAN the HOST AND REQUESTER DO NOT NEED TO BE ON THE SAME LAN, USE THE VPS AS THE MIDDLE GROUND IN APPS SO THAT YOU CAN DO IT CROSS WIFIS THROUGH INTERNET". Additive: a host that sends a real address works exactly as before.

- **Why:** a laptop on home Wi-Fi or a phone on mobile data sits behind a router, so the network can't open a connection to it (PUT/GET/DELETE `/replicas/...`, `POST /audit`). Before this, a host had to be reachable at `http(s)://host:port`: same LAN, a tunnel or a forwarded port.
- **Register / heartbeat:** `url` may be the word `"relay"` ("I can't be reached; I'll connect out and fetch my work"). The coordinator stores it as `relay://<provider_id>` and answers that in `url`. Everything else in register and heartbeat is unchanged, including the network key (#10).
- **New host endpoints** (P = the host's own `X-Provider-Token`; another host's token or none: 401):

| Method + path | Request | Response |
|---|---|---|
| `POST /api/providers/{id}/relay/poll?wait=20` (P) | – | `{"tasks":[{"id","method","path","headers","has_body","body_bytes"}]}` as soon as there is work, or `[]` after `wait` seconds (at most 60) = ask again. 409 `NOT_RELAY` for a host registered with a direct address |
| `GET /api/providers/{id}/relay/{task_id}/body` (P) | – | the bytes sent with the task (for example the copy to store); 404 when the task is finished or timed out |
| `POST /api/providers/{id}/relay/{task_id}/result` (P) | raw body = the host's response body; header `X-Relay-Status` (HTTP status, 100–599); header `X-Relay-Headers` (JSON of response headers, optional) | `{"ok":true}`; 400 for a bad status; 404 when the task is finished or timed out |

- **What a task is:** exactly the request the network would have sent to the host's own HTTP API (§9): `PUT/GET/DELETE /replicas/{file_id}`, `POST /audit`, `GET /health`, `POST /demo/...`. The host runs it against itself and posts the answer. Only `Content-Type`, `X-Served-By` and `X-Read-Hash` come back from `X-Relay-Headers`.
- **Timing:** a connected host is always waiting in a poll, so a task is picked up at once. A host that hasn't polled in 45 s counts as not connected: calls to it fail at once (like "connection refused"), so a download moves on to the next holder without waiting. A copy moving to or from the host may take up to 15 minutes; every other request (audits!) keeps its usual deadline plus 1.5 s, so a host still can't fetch data from elsewhere while answering a spot-check.
- **Nothing on a relay host listens to the outside.** The Python agent with `--advertise-host relay` listens on 127.0.0.1 only (for its own app). The phone agent (Echidna's Source, Kotlin) has no listening socket at all.
- **`ProviderInfo` adds `"link": "relay"|"direct"`** (additive).
- **Agent:** `python -m provider --advertise-host relay` registers with `"relay"` and runs the poll loop (up to 16 tasks per poll, at most 4 running at once). The Echidna's Source apps always use relay mode.
- **Not changed:** the requester side. Apps upload and download through the coordinator as before. A relay host can't be read directly when the coordinator is down (#5's direct read skips `relay://` holders); that's the price of hosting from behind a router.
- **Compatibility:** an old coordinator answers 400 to `url: "relay"`, so update the coordinator first. Old hosts and apps need no change.
- **Rollback:** restore `coordinator/routes_providers.py`, `coordinator/context.py`, `coordinator/app.py`, `coordinator/views.py` and `provider/agent.py` / `provider/__main__.py`, and delete `coordinator/relay.py`. Relay hosts then fail to heartbeat (400) and go offline; their copies are re-made elsewhere by repair. The database needs no change (a `relay://` url is just text).
- **Tests:** `tests/relay_test.py` (18 checks: register, copies in and out, spot-checks in time through the relay, an 8 MB round trip, offline handling, wrong token 401, direct host 409, unknown task 404). Live: `laptop-host` and `phone-host` on the Oracle network, both relay.

## #12 · Standby hosts: the cloud host stores and serves only when no other host can (behaviour change, config) · 13 Dec 2026

**Modules:** 01 (coordinator: placement candidates), 03 (integrity: which holder serves), `tests/`. Approved by the owner: "DO NOT USE VPS UNTIL THE HOSTS ARE OFFLINE" and "HOST WORKS WHEN THE LAPTOP IS ON AND WHEN IT ISNT ONLY THEN it shifts to VPS".

- **Config:** env `BZ_STANDBY_HOSTS` (comma-separated host ids or names) and/or config `"standby_hosts": [...]`. Empty (the default) = every host is equal, exactly as before.
- **Placement:** while at least one main (non-standby) host is online and has room for the file (or already holds it), standby hosts are left out of the candidates. So new copies go to main hosts first; a standby host gets a copy only when no main host can take it, for example the laptop and the phone are both off.
- **Serving:** downloads try online main holders first and a standby holder last, so the cloud host serves only when no other holder answers.
- **Repair is unchanged:** a file whose main holders went away is still copied to whatever can take it, the standby included. Copies the standby already has are kept as extra protection.
- **`ProviderInfo` adds `"standby": bool`** (additive).
- **Oracle setup:** `/etc/arom/coordinator.env` has `BZ_STANDBY_HOSTS=<arom-host-1's id>` (ORACLE-SETUP.md).
- **Rollback:** unset `BZ_STANDBY_HOSTS` (and remove `standby_hosts` from config.json) and restart the coordinator.
- **Tests:** `tests/relay_test.py` checks 2–4: standby untouched while the laptop is on; laptop off → new uploads and missing copies go to the standby and downloads come from it; laptop back → downloads come from the laptop again.

## #13 · Share links built (the §8 stretch, plus "turn off" and a name lookup; additive) · 14 Dec 2026

**Modules:** 01 (coordinator), Clear Sky app. Asked for by the owner: "MAKE SURE ALL THE FEATURES ARE BEING COVERED". The two §8 endpoints are as the contract already described them; two endpoints are added.

| Method + path | Request | Response |
|---|---|---|
| `POST /api/files/{id}/share` (U, owner only) | – | 201 `{"share_token"}`: a new random token (32 characters) each time; another user's file: 404 |
| `DELETE /api/files/{id}/share` (U, owner only) | – | `{"ok":true,"revoked":n}`: every link to the file stops working |
| `GET /api/share/{file_id}?t=<token>` (no account) | – | `{"file_id","enc_name","size_cipher"}`: what the share page needs to show the file |
| `GET /api/share/{file_id}/blob?t=<token>` (no account) | – | the locked container, from any online holder (main hosts first, #12) or staging; 503 `NO_HOLDER_ONLINE` |

- **Wrong token, unknown file, turned-off link and deleted file all answer the same 404**, so a token can't be used to learn whether a file exists.
- **The server keeps only `sha256(token)`** (new table `shares`), and the access log shows `?t=<hidden>`. Deleting a file deletes its links.
- **The key never reaches the network:** the link is `https://<network>/#/share/<file_id>/<base64url(file_key)>/<token>` (§13). Browsers never send the `#` part. The coordinator serves the share page at `/` (`coordinator/share_page.html`), which unlocks the file in the visitor's browser with `/webcrypto/bzcrypto.js`.
- **Clear Sky:** the file sheet's "Share link" makes a link, shows it with a Copy button, and offers "Turn off every link to this file". The link isn't saved in the app; it's made again each time.
- **Rollback:** restore `coordinator/app.py`, `coordinator/routes_files.py`, `coordinator/db.py`, `coordinator/__main__.py` and delete `coordinator/share_page.html` (backup on the VPS: `/opt/arom/backup-share-202612140025`). The `shares` table can stay.
- **Tests:** `coordinator/test_coordinator.py` `TestShareLinks` (owner-only, no-account open, wrong/missing token 404, only the hash stored, turn off, delete ends links) and `TestAccessLog.test_share_tokens_never_reach_the_access_log`. Live: a Clear Sky link opened in a browser with no account; name and bytes matched; after "turn off" the same link said it no longer works.

### #11 fix · relay deadlines start when the host sees the request · 14 Dec 2026

Not a contract change (no endpoint or field changes); recorded here because it changes #11's timing rule.

- **What happened (live, 14 Dec 06:03 IST):** laptop-host came back online after the laptop was shut down overnight. In the same seconds it was sent the copies it had missed and a burst of spot-checks. Its 4 relay workers were busy with the copies, so the spot-checks waited in line on the host and timed out before the host even fetched them. 33 "no answer (RelayTimeout)" failures in one second dropped its reputation to 0.11 and it was **suspended**, with 0 bad proofs.
- **Fix, coordinator (`coordinator/relay.py`):** a relayed request's deadline now starts when the host can first see it: when it fetches the body (an audit's leaves are in the body), or when it picks the task up if there's no body. Waiting in line still has limits (pick up within 25 s, start within 60 s more). A host that sees the challenge and answers late still fails exactly as before. A download (`GET /replicas/...`) now moves on to the next holder if the host doesn't pick up within 6 s (it used to wait 25 s when a host had just gone off).
- **Fix, both agents (Python `provider/agent.py`, phone `HostAgent.kt`):** two worker pools, copies (3) and everything else (4). Handing a task to a pool never blocks, so polling never stops while copies are moving.
- **Reinstating a host hit by this:** `python -m coordinator.admin reinstate <host> --why "..."` (new, `coordinator/admin.py`, run on the coordinator's machine). Back to `active` with the starting reputation and an event in the log; refused for a host with bad proofs. `show` lists hosts.
- **Tests:** `coordinator/test_coordinator.py` `TestRelayTiming` (fails on the old relay code, passes now) and `TestAdminReinstate`; `tests/relay_test.py` 19/19 (new: 20 spot-checks at once while copies move; the download check now passes in 6 s, it took 25 s before).

## #14 · One copy per file, placed on whichever host is on (config, off by default; behaviour change on Oracle) · 14 Dec 2026

**Modules:** 01 (coordinator: candidates, `/api/status`, relay), 03 (integrity: repair, liveness), config, Clear Sky and Echidna's Source wording, `tests/`. Approved by the owner: "make sure the hosting is chosen dynamically which ever host is available they get chosen and forget 3 backups make only one back up for now".

- **Config:** `"replicas"` (already there, default 3) is **1 on Oracle**. New `"dynamic_placement": false` (default) is **true on Oracle**. The LAN demo keeps 3 copies planned around hosts' shifts.
- **With `dynamic_placement` on:**
  - **Placement:** new copies (uploads and repairs) go only to hosts that are online now. The standby (#12) is used only when no main host is online with room. If no host at all is online, the old list is used and the copy waits, kept in staging.
  - **Hand-back:** a copy on a standby host moves to a main host as soon as one is online. Once main hosts hold `replicas` stored copies, the standby's copy is retired and deleted. So the cloud host only stands in.
  - **Lost copies come back:** when a host returns, its copies marked `lost` (away longer than `lost_after_sim_h`) are spot-checked again while the file has fewer than `replicas` stored copies; a pass makes them `stored`. With one copy this is the only way such a file comes back.
- **`GET /api/status` adds `"replicas"` and `"dynamic_placement"`** (additive). Clear Sky shows the real number ("kept as 1 copy").
- **Relay, also in this change:** a poll whose host has gone (connection closed, for example the agent was killed) is never handed work, and the host counts as disconnected at once instead of for 45 s; a queued request fails as soon as its host is no longer connected.
- **What one copy means:** a file is only reachable while the host holding it is on, and if that device breaks the file is gone. The apps say so (Clear Sky help and terms). Set `"replicas": 2` (or more) in `/etc/arom/config.json` and restart for more safety; repair then adds copies on hosts that are on.
- **Live result (14 Dec):** after the switch, the phone's copies passed 76/76 re-checks and every file settled to one copy on people's devices (33 on the phone, 3 on the laptop and the phone); the VPS copies were retired.
- **Rollback:** remove `replicas` and `dynamic_placement` from `/etc/arom/config.json` and restart (3 copies again; repair rebuilds them). Code backup: `/opt/arom/backup-onecopy-202612140114`.
- **Tests:** `tests/single_copy_test.py` 10/10 (one copy on the laptop; laptop off → the phone; both off → the standby; laptop back → moved off the standby and deleted there; a lost copy counts again after a re-check); `TestRelayTiming.test_no_work_for_a_closed_poll`; `tests/relay_test.py` 19/19 and all unit tests with the defaults.

## Live setting · Network key switched off on Oracle (no code change) · 15 Dec 2026

The owner approved switching it off: "this is just a prototype so 1. for as long as it doesnt cost me credits or money it should be fine".

- **What changed:** `BZ_NETWORK_KEY` is commented out in `/etc/arom/coordinator.env`, so any freshly downloaded Echidna's Source can join as a host with no key. Leave the app's "Network key" box empty.
- **Still in place:**
  - the sign-in and sign-up rate limits (#10 I2);
  - new hosts start on a trial;
  - spot-checks, reputation and suspension.
- **Known risk while files are kept as one copy (#14):** a host that joins, takes a file's only copy and deletes it loses that file. For safety, set `"replicas": 2`.
- **Undo:** `sudo sed -i 's/^#BZ_NETWORK_KEY_OFF_15DEC=/BZ_NETWORK_KEY=/' /etc/arom/coordinator.env && sudo systemctl restart arom-coordinator`. Backup: `/opt/arom/backup-nokey-202612151532`.

## Server speed: pooled connections and grouped queries (no API change) · 25 Dec 2026

Not a contract change: every endpoint, field and event is the same. Recorded because CONTRACT §11.1 says `ctx.db()` gives a new connection on each call.

- **Why:** the repair pass runs every 3 s and opened about 4 database connections per file, on the server's main thread. With 300 files it held up every other request for about 2.5 s (measured on Windows; opening a connection is probably cheaper on Linux).
- **`ctx.db()`** now hands out a pooled connection. Two callers never hold the same one, and `close()` rolls back anything uncommitted, as before. The pool closes when the server stops.
- **Repair pass, `GET /api/files`, `/api/location-changes`, `/api/network`:** one grouped query for all files instead of several per file.
- **Three new indexes** (`replicas_status`, `replicas_provider`, `files_owner`), added on the next start.
- **Rollback:** restore the previous `coordinator/` and `integrity/core.py`. The indexes can stay.
- **Tests:** `coordinator/test_speed.py`.
