# Module 03: Integrity (Merkle proofs, audits, liveness, delivery, repair, receipts)

| | |
|---|---|
| **Model** | Opus 5.5 |
| **Effort** | high |
| **Priority** | Core |
| **Time budget** | 2.5–3.5 h |
| **Depends on** | `CONTRACT.md`; calls `placement` (02) through its contract functions; runs inside the coordinator (01) via `CoordinatorContext` |

## Read first
1. `../README.md`
2. `../CONTRACT.md`: all of it, especially §7 (statuses + replica lifecycle), §9 (provider API), §11.1 and §11.3 (your interface), §12 (Merkle + vectors), §14 (receipts), §16 (flows)

## Your job
You make the promise true: **"3 good copies, reachable at any hour, and we'd notice if anyone cheats."**

You deliver copies to hosts, prove they still hold them, notice devices that should be on but aren't, and re-create lost or corrupted copies on a device whose hours fill the gap. You also sign storage receipts.

## You own
- `shared/merkle.py`. **Deliver this FIRST (within ~30 min).** Module 04 (provider) is waiting for it.
- `integrity/` (package)

Don't edit the DB schema (01 owns it). Write only the columns CONTRACT §7 marks for 03.

## Part 1: `shared/merkle.py`
- Implement CONTRACT §12 exactly: the functions, the 0x00/0x01 domain bytes, and odd nodes **promoted, not duplicated**.
- Standard library only.
- Unit test (`integrity/test_merkle.py`) with all three test vectors and the three listed proofs.
- Also test that `verify_proof` rejects:
  - a flipped leaf byte
  - a wrong index
  - a truncated proof

## Part 2: the integrity package (CONTRACT §11.3)

### Background (`run_background(ctx)`)
Start three asyncio tasks. Each must catch and log **every** exception and keep looping; a crashed loop is a failed demo.

**1. Audit loop** (every `audit.interval_s`)
- **Pick:** up to `audit.batch` random replicas with status `stored` whose provider `ctx.provider_status(row) == "online"` **and** is scheduled on (not near a boundary).
- **Challenge:** choose `leaves_per_audit` distinct random leaf indexes and a nonce (`secrets.token_hex(8)`). `POST {url}/audit` with `X-Provider-Token` and timeout `audit.deadline_s`.
- **Pass** only if:
  - the response echoes `file_id` and `nonce`
  - it has one item per requested leaf
  - each item verifies against `files.merkle_root` via `verify_proof`
- **Record** an `audits` row. Update `audits_ok` / `audits_fail` and reputation `r = (1−α)·r + α·x`. Emit `audit.result`.
- **Bad proof** (wrong data, not a timeout):
  - replica → `corrupt`; emit `replica.failed`
  - `bad_proofs += 1`; `ctx.provider_event(id, "bad_proof")`
  - if `bad_proofs ≥ suspend_after_bad_proofs` or `reputation < suspend_below`: state `suspended` and `ctx.provider_event(id, "suspended")`
- **Timeout or connection error** (while scheduled on): counts as a fail for reputation, but the replica isn't corrupt. Liveness handles it.
- **Vetting:** a `vetting` provider with `audits_ok ≥ vetting.audits_to_pass` and `audits_fail == 0` → `active`, plus `ctx.provider_event(id, "promoted")`.

**2. Liveness loop** (every 1 s)
- **Provider becomes `offline_unexpected`:**
  - set `unexpected_since_sim` (if empty)
  - its `stored` replicas → `suspect`
  - emit `replica.failed` with status `suspect`
- **Still unexpected after `lost_after_sim_h` sim hours** (compare with `ctx.clock.now()`): its `suspect` replicas → `lost`.
- **Provider back `online`:**
  - clear `unexpected_since_sim`
  - audit each `suspect` replica right away: pass → `stored`, fail → `corrupt`
  - with `dynamic_placement` (CONTRACT-CHANGES #14): also audit its `lost` replicas of files that have fewer than `replicas` stored copies; pass → `stored`
- **`dynamic_placement` (#14) in the repair loop:** a file whose stored copy is on a standby host gets a pending copy on a main host that is online now; once main hosts hold `replicas` stored copies, the standby's copy → `to_remove` (deleted from its disk).
- **`offline_expected`** never changes anything. This is the team's idea, so test it.

**3. Delivery + repair loop** (every `repair.interval_s`)
- **a. Deliver pending replicas:**
  - for each `pending` replica whose holder is online (`provider_status == "online"`)
  - read the bytes from staging if present, else `fetch_replica` from a good holder
  - `PUT {url}/replicas/{file_id}` with headers `X-SHA256`, `X-Merkle-Root` and the token (timeout 30 s)
  - 2xx → `stored`, emit `replica.stored`
- **b. Repair missing copies:**
  - for each non-deleted file with `count(stored)+count(pending) < replicas`
  - call `placement.choose_holders(ctx.placement_candidates(size, exclude=current holders), size, replicas, keep=[stored+pending holders], predicted=ctx.predicted())`
  - insert a `pending` replica for each new holder and emit `repair.started` (source = `staging` or the provider you'll copy from)
  - emit `repair.done` (with the new coverage) when it turns `stored`
- **c. Clean staging:** when a file has ≥ `replicas` stored copies and `in_staging = 1`, delete `data/staging/<id>.bz1` and set `in_staging = 0`.
- **d. Remove old copies:**
  - mark replicas of deleted files, plus old `corrupt`/`lost` rows after a successful repair, as `to_remove`
  - `DELETE` them on the holder when it's online → `removed`
- **e. Emit `file.status`** whenever a file's derived status or good/online counts change.

### Functions called by the coordinator
- **`deliver_now(ctx, file_id)`:** run step (a) for this file right now, in parallel over its holders. **Don't wait** for offline holders; they stay `pending`.
- **`fetch_replica(ctx, file_id)`:**
  - try `stored` holders that are `online`, best reputation first
  - `GET /replicas/{id}` and check sha256 against `files.sha256`
  - mismatch → `corrupt` + emit, then try the next holder
  - return `(bytes, provider_id)`, or `None`
- **`verify_file(ctx, file_id)`:** for each non-removed replica, return a result:
  - `pending` replica → `pending`
  - holder not online → `offline_expected` / `offline_unexpected` from status
  - otherwise audit it now with 2× `leaves_per_audit` → `pass` / `fail`

  Shape: CONTRACT §8.
- **`request_exit(ctx, provider_id)`:** graceful exit.
  - create replacement `pending` replicas elsewhere (as in repair) for every copy on that provider
  - deliver them, copying **from the exiting provider** while it's still online
  - once each replacement is `stored`, DELETE the old copy and mark it `removed`
  - return when done, or after 120 s real

### Receipts (CONTRACT §14)
- Create `data/receipt_key.pem` (EC P-256) on first use.
- **`make_receipt`:**
  - build the dict: integers and strings only, `coverage_bp` = round(c1 × 10000), holders sorted
  - make the canonical string and sign it with ECDSA-SHA256
  - convert the DER signature to raw r‖s (64 bytes) and base64 it
  - store `receipt_json` = canonical and `receipt_sig` on the `files` row
  - return `(receipt_dict, sig_b64)`. 01 adds `receipt_canonical` from the row.
- **`receipt_public_jwk`:** `{"kty":"EC","crv":"P-256","x","y"}` (base64url, no padding).

## Tests
- `integrity/test_merkle.py`: as above.
- `integrity/test_integrity.py`:
  - run fake providers: tiny `http.server` threads implementing CONTRACT §9 `/replicas`, `/audit` and `/demo/tamper`
  - use a temp SQLite DB with the CONTRACT §7 schema and a minimal fake `ctx`
- **Cases:**
  - deliver to 3 → all `stored`, staging deleted
  - audit pass
  - tamper → `corrupt` → repair onto a 4th fake provider → back to 3 `stored`
  - holder off by schedule → no penalty and no status change (**must test**)
  - holder unexpectedly off → `suspect` → after the sim hours → `lost` → repaired
  - holder returns → `suspect` → `stored` after passing an audit
  - vetting → promoted after 10 passes
  - receipt signature verifies with `cryptography`, and the raw signature is exactly 64 bytes

## Definition of done
CONTRACT §17, plus:
- the loops survive provider crashes and timeouts
- no status flapping at schedule edges (respect `near_boundary`)

## Status (built 3 Dec 2026)
- **Works:**
  - `shared/merkle.py` matches all CONTRACT §12 vectors. `verify_proof` also rejects a wrong index, because the proof's L/R path must fit the index.
  - The 3 background loops: audit, liveness, delivery + repair + cleanup + `file.status`.
  - `deliver_now`, `fetch_replica` (sha-checked; a mismatch marks the copy corrupt), `verify_file`, `request_exit`.
  - Signed receipts: ECDSA P-256, raw r‖s, base64 (`integrity/receipts.py`, key in `data/receipt_key.pem`).
  - Vetting → active after 10 clean passes; suspension after 2 bad proofs or low reputation. A suspended host's copies are marked `lost` and repaired.
  - **Scheduled-off hosts are never penalised** (tested).
- **Additions (CONTRACT-CHANGES #4):**
  - **Re-staging:** shift hosts never overlap, so the coordinator keeps a temporary copy while copies are pending.
  - **No penalty without an answer:** if a host doesn't answer while it's off by schedule, nothing is recorded.
  - **Hand-over downloads:** a holder that is scheduled on but hasn't sent a heartbeat yet is also tried for downloads.
  - **Missing copy:** a `404` on audit means the copy is gone (wipe), so it's marked `lost` and counts as a failed audit. It is not counted as a bad proof.
  - **Suspect copies still count** as holding the file, so repair waits until they're `lost`. That's tests drill d.
- **Not done / known issues:**
  - Bit rot hits about 2% of leaves and each audit samples a few, so catching it can take several audits. That's expected for spot-checks.
  - A graceful exit waits at most 120 s real for the new holders. After that, the old copy is removed anyway and the repair finishes later from staging.
- **How to test:** `python -m unittest discover -s integrity -p "test_*.py"`. 19 tests (5 Merkle + 14 integrity against fake hosts), all passing. "ConnectionResetError" lines on Windows are harmless socket noise.
