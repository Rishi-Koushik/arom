# Module 06: User web app

| | |
|---|---|
| **Model** | Sonnet 5.5 |
| **Effort** | medium |
| **Priority** | Core |
| **Time budget** | 2 h |
| **Depends on** | `CONTRACT.md` §8 (API) and §13; the JS API in `../webcrypto/README.md` (module 05). Start with mocks; switch to the real coordinator when 01 is up. |

## Read first
1. `../README.md`
2. `../CONTRACT.md` §4, §8 (API shapes), §10 (events), §13 (what the browser does), §14 (receipts)
3. `../webcrypto/README.md` (the JS API you call)

## Your job
The page a user (**A**) sees at `http://<coordinator>:8000/`: sign up, upload, see where the copies live, download, verify, and see the bill.

It should look calm and trustworthy. Judges will see it on a projector.

## You own
`webapp/`: `index.html`, `app.js`, `style.css`, `mock/*.json`, and any small helper JS files.
- Plain HTML/CSS/ES modules.
- **No frameworks, no CDN, no web fonts.** The venue Wi-Fi may have no internet.

## Screens
1. **Sign up / Log in.**
   - **Sign up:** `newUserSalt()` → `deriveUserKeys(password, salt)` → `POST /api/users/register`.
   - **Log in:** `GET /api/users/salt?name=` → `deriveUserKeys` → `POST /api/users/login`.
   - **Keep in memory only:** the token and `encKey`. The token may also go in `sessionStorage`.
   - **After a reload,** ask for the password again to "unlock". **Never store the password or keys.**
   - Show a spinner while PBKDF2 runs (~0.5–1 s).
2. **My files.**
   - **Upload:** drag-and-drop or a picker. Show progress in 3 phases: "Compressing → Encrypting on this device → Uploading". Use `XMLHttpRequest` upload progress for the PUT. Call `PUT /api/files/{fileId}` with `X-Enc-Name` and `X-SHA256` from `encryptFile`.
   - **List:** `GET /api/files`. File names are decrypted locally with `decryptName`. Show:
     - size
     - a status chip (stored / staging / degraded / lost)
     - a **"3 copies · 2 online now"** line
     - a coverage bar (`c1`)
     - the 3 holders with their hours labels, plus a green/grey/red dot per holder status
   - **Actions:**
     - **Download:** `GET …/blob`, then `decryptFile`, then save. Show "served by <device>" from `X-Served-By`. On 503, say when the next device comes online.
     - **Verify:** `POST …/verify`, a per-holder result list, and the receipt check via `verifyReceipt(receipt_canonical, receipt_sig, jwk)` with a ✓ "Signed by the network".
     - **Delete.**
     - **Share** (stretch): CONTRACT §8 share endpoints + §13 link format.
   - **Live refresh:** subscribe to `GET /api/events`. On `replica.stored`, `repair.*`, `file.status` or `audit.result` for my files, refresh that row.
   - **Location record (always):** keep `localStorage["bz-locations"]` = for each `file_id`, the holders' `provider_id`, `name`, `device_type`, `url` and `replica_status`, plus an `updated` time. Write it on every `FileInfo` you receive, refresh it on `repair.done` / `replica.stored` / `file.status` and on login, and remove it on delete. On screen, show the device name and type, not the raw `url`. Rule: `CONTRACT-CHANGES.md` #1.
   - **Catch up after being away:** at app start, after login, and whenever the event stream reopens after an error (or the browser fires `online`), call `GET /api/location-changes?since=<localStorage["bz-locations-since"]>` (repeat while `more`). Save `bz-locations` from the returned `files` **first**, then save `last_id` as `bz-locations-since`. If a copy moved, show one "While you were away" notice with device names (e.g. "Report.pdf moved from Lab-PC-A to Old-Phone-F"). Live events also move `bz-locations-since` forward. Rule: `CONTRACT-CHANGES.md` #2.
3. **Become a host.**
   - Explain in 3 lines: offer spare space, choose usage hours, earn credits.
   - Show the presets from `GET /api/presets` as cards with a 24-hour bar each.
   - Include a **"Describe your hours in words"** box. It calls `POST /api/ai/parse-schedule` and shows the parsed hours on the 24-hour bar. Hide the box if the endpoint returns 501.
   - Show the exact command to run on the device (from CONTRACT §2 / the provider README), with the coordinator address filled in.
4. **Bill.**
   - Your stored GB and this month's bill so far, from `GET /api/ledger/summary` (find yourself by `user_id`).
   - A **calculator**: a GB input → `GET /api/ledger/quote?gb=` → our price vs Google One vs Backblaze B2.
   - Show the **"demo scale: 1 MB billed as 1 GB"** label when `demo_scale > 1`.

## Details
- **Secure context:** if `window.isSecureContext` is false, show a banner explaining that encryption needs `https://` or `localhost` (see `../webcrypto/README.md`). Don't fail silently.
- **Errors:** show the API's `error.message`, never a stack trace.
- **Accessibility:** labels on inputs, keyboard focus states, contrast ≥ 4.5:1.
- **Mock mode:** with `?mock=1`, read `mock/*.json` instead of the API (same shapes as CONTRACT §8) and use a fake crypto stub, so you can build before 01 and 05 are ready. **Remove nothing for the demo;** mock mode is only turned on by the query string.

## Tests
- **Manual checklist** (write it in Status):
  - sign up
  - log out / log in
  - upload 3 files (small text, ~5 MB PDF, a JPG), then download each and compare
  - verify shows ✓ for the receipt
  - a holder going offline updates the row live
  - wrong password → clear error
  - a non-secure-context banner appears over plain-http LAN IP
- If 05's `test.html` passes, crypto is fine. Your job is wiring and UX.

## Definition of done
CONTRACT §17, plus:
- works against the real coordinator with real providers
- mock mode still works

## Status (fill in when done)
- Works:
- Not done / known issues:
- Manual test checklist results:
