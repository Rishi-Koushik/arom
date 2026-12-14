# 1 GB upload limit: decision cases and theoretical test results

> **Status:** proposal, not built. Every result here is **theoretical**. Each one is worked out from the logic in `CONTRACT.md` §3, §8, §13 and `SUPREME-README.md`, not from running code. Nothing in this file proves the code works. Once the change exists, the real tests in §6 must be run.
>
> **Change being tested:** `max_file_mb` goes from 100 to 1000. The browser compresses and encrypts in a streaming way, and a selection over the limit is uploaded in batches. The BZ1 format, crypto and Merkle rules are unchanged.

---

## 1. Facts the logic depends on

| # | Fact | Source |
|---|---|---|
| F1 | BZ1 `plain_len` is u64 and `chunk_count` is u32. 1 GB at 1 MiB chunks is about 954 chunks, far below the u32 limit (4.29 billion). **The format needs no change.** | CONTRACT §13 |
| F2 | Every chunk's AAD includes the 32-byte header, and the header contains `plain_len`. **So the compressed length must be known before the first chunk is encrypted.** | CONTRACT §13 |
| F3 | Per-chunk overhead is 12 B nonce + 16 B tag = 28 B. 1000 MB of compressed data → about 954 chunks × 28 B ≈ 26.7 KB overhead. | CONTRACT §13 |
| F4 | gzip is skipped for jpg, png, gif, webp, mp4, mkv, mp3, zip, rar, 7z, gz. | CONTRACT §13 |
| F5 | A file that is too large gets 413 `TOO_LARGE` from `PUT /api/files/{id}`. | CONTRACT §8 |
| F6 | MB = 10⁶ bytes and GB = 10⁹ bytes. The limit is **1,000,000,000 bytes of container** (what the server receives). | CONTRACT §4 |
| F7 | Merkle leaves are 1024 B, so 1 GB is about 976,563 leaves and a tree depth of 20. A spot-check reads 4 leaves. | CONTRACT §12, config |
| F8 | Web Crypto works only on https or localhost. | SUPREME §8.8 |

**Design result from F2:** we can't stream "gzip → encrypt" in one pass. The flow has to be:
1. gzip-stream the file into a **disk-backed Blob**, built from parts.
2. Read `plain_len` from that Blob.
3. Build the header.
4. Stream-encrypt the Blob chunk by chunk into another Blob of parts.
5. Upload.

The whole file is never held in memory, and BZ1 does not change.

---

## 2. Every "if" case (decision table)

### 2.1 Selection stage (browser, phone A)

| ID | If… | Then… |
|---|---|---|
| S1 | No file is selected | The Upload button stays disabled |
| S2 | One file, original size ≤ 1 GB | Go to compression (2.2) |
| S3 | One file, original size > 1 GB, compressible type | Try compression. The limit is judged **after** compression (C4/C5) |
| S4 | One file, original size > 1 GB, already-compressed type (F4) | Reject immediately: "File over 1 GB after compression. Split it first." No time is spent on compression |
| S5 | Several files, total ≤ 1 GB | One batch, uploaded one file after another |
| S6 | Several files, total > 1 GB | Split into batches of ≤ 1 GB each (B1–B6) |
| S7 | A 0-byte file | Allowed: `plain_len` = 0, `chunk_count` = 1 (CONTRACT rule) |
| S8 | The same file is selected twice | Both copies upload. They get different `file_id`s and different random nonces, so the server can't tell they are the same file (no dedup, which is a privacy feature) |
| S9 | The page is not https or localhost | Block before selection: "Encryption needs https or localhost" (F8) |
| S10 | The user isn't logged in | Redirect to login. No key exists, so nothing can be encrypted |

### 2.2 Compression stage

| ID | If… | Then… |
|---|---|---|
| C1 | The type is on the skip list (F4) | flag bit0 = 0. Bytes are copied as-is |
| C2 | Compressible type | Stream through `CompressionStream('gzip')` into a Blob. flag bit0 = 1 |
| C3 | The gzip output is **larger** than the original (random data) | Use the original instead, with flag bit0 = 0 (smaller wins) |
| C4 | Container size ≤ 1,000,000,000 B | Continue to encryption |
| C5 | Container size > 1,000,000,000 B | Stop. "After compression this is X MB, over the 1 GB limit." Throw away the temporary Blob |
| C6 | The browser runs out of disk or quota for the temporary Blob | Abort with a clear error. Nothing is sent |
| C7 | The user cancels | Stop the stream and drop the Blobs |
| C8 | `CompressionStream` is missing (old browser) | Fall back to no compression (flag 0). The limit then applies to the raw size |

### 2.3 Encryption stage

| ID | If… | Then… |
|---|---|---|
| E1 | `plain_len` is known (always true, because of the two-pass design) | Build the header, then encrypt chunk *i* with AAD = header ‖ u32be(i) |
| E2 | The last chunk is shorter | Its length = `plain_len − (n−1)·chunk_size` |
| E3 | Web Crypto throws mid-way | Abort. Nothing is sent |
| E4 | The tab is backgrounded on mobile and throttled | Keep going, but slowly. Show "keep this tab open" |
| E5 | The tab is killed or the phone reboots | All work is lost and the user restarts. **Nothing partial reaches the server** |

### 2.4 Upload stage (A → C)

| ID | If… | Then… |
|---|---|---|
| U1 | Container ≤ limit, the coordinator accepts | 201 + receipt |
| U2 | Server limit < client limit (config mismatch) | 413 `TOO_LARGE`. The client shows the server's limit |
| U3 | sha256 mismatch | 400 `BAD_HASH`. Retry once, then fail |
| U4 | Header length doesn't add up | 400 `BAD_CONTAINER` |
| U5 | `file_id` already exists | 409 `EXISTS` |
| U6 | Fewer than 3 hosts are online, or none at all | 503 `NO_PROVIDERS` (none), or it's accepted into staging and the status is `staging`/`degraded` (fewer than 3) |
| U7 | Wi-Fi drops mid-upload (**single-PUT version**) | The whole upload fails and must restart from 0 |
| U8 | Wi-Fi drops mid-upload (**chunked version**, optional additive endpoint) | Resume from the last acknowledged part |
| U9 | The coordinator's staging disk is full | 507 `INSUFFICIENT_SPACE` (proposed). The file is not stored |
| U10 | The session token expires during a long upload | 401. Re-login, then restart (single PUT) or resume (chunked) |

### 2.5 Placement and replication (C → B ×3)

| ID | If… | Then… |
|---|---|---|
| P1 | 3 hosts with enough free space whose hours cover 24 h | Push to all 3, then delete staging (invariant 5) |
| P2 | A chosen host lacks 1 GB of free space | It returns 507. Pick the next host by coverage |
| P3 | No set of 3 hosts with space covers 24 h | Store on the best available hosts and send a `placement.gap` warning |
| P4 | A host goes offline (expected) mid-transfer | Mark the replica `pending`. Retry when its window opens. No penalty (invariant 3) |
| P5 | A host goes offline (unexpected) mid-transfer | Mark it `pending`/`failed`. Pick another host |
| P6 | The host-side sha256 or Merkle root doesn't match | 400 `BAD_HASH`. Re-send once, then mark the host suspect |

### 2.6 Later life of the file

| ID | If… | Then… |
|---|---|---|
| L1 | Spot-check | Read 4 random leaves plus about 20 proof hashes. The cost doesn't depend on file size |
| L2 | A copy is lost | Repair copies 1 GB from another holder. This is slow, so the repair loop should not start more than one 1 GB repair per host at a time |
| L3 | Download | Fetch from any online holder, check sha256 (invariant 4), decrypt in the browser chunk by chunk, gunzip-stream, save |
| L4 | Phone A is destroyed | Log in on another device → the same password-derived key (PBKDF2 + salt on C) → download works |
| L5 | Billing | It's charged by GB-month as before. In demo scale, 1 MB = 1 GB, so a 1 GB file shows as about 1,000 "GB" — **check that the on-screen label still makes sense** |

### 2.7 Batching (selection > 1 GB)

| ID | If… | Then… |
|---|---|---|
| B1 | Files are sorted largest first and packed into batches with a total ≤ 1 GB (first-fit) | Gives the fewest batches |
| B2 | Any single file is over 1 GB on its own | It's rejected (S4/C5) and the rest still batch |
| B3 | A batch's size is only known after compression | Pack by **original** size first. After compression, sizes only shrink or stay the same (C3), so a batch never grows past the limit |
| B4 | One file in a batch fails | Mark that file failed and carry on with the others |
| B5 | Batches run one after another | Upload one file at a time, so a phone never holds more than one file's temporary Blobs |
| B6 | The user cancels during batch *k* | Files that already finished stay stored. The rest are dropped |

---

## 3. Functional tests (theoretical results)

| Test | Input | Expected | Theoretical result | Why |
|---|---|---|---|---|
| FT1 | 50 MB .txt | Stored, 3 copies | ✅ PASS | Same as today |
| FT2 | 999 MB .txt, gzips to ~150 MB | Stored | ✅ PASS | C2 → C4 |
| FT3 | 1.5 GB .txt, gzips to 300 MB | Stored | ✅ PASS | S3 → C4. The limit is applied after compression |
| FT4 | 1.2 GB .mp4 | Rejected before compression | ✅ PASS | S4 |
| FT5 | 1.0 GB random .bin (doesn't compress) | Rejected | ✅ PASS | C3 keeps the raw size: container = 10⁹ + 26.7 KB > limit (C5) |
| FT6 | Exactly 999,970,000 B .mp4 | Container ≈ 999,996,700 B ≤ limit | ✅ PASS | The edge case: overhead must be counted (F3) |
| FT7 | 0 B file | Stored, `chunk_count` = 1 | ✅ PASS | S7 |
| FT8 | Header for 1 GB | `chunk_count` = 954, `plain_len` correct | ✅ PASS | F1 |
| FT9 | Flip one byte in the header after encryption | Decrypt fails (GCM tag) | ✅ PASS | F2: the header is in the AAD |
| FT10 | 3 files of 600 MB each | 3 batches: [600] [600] [600] | ✅ PASS | B1 (600 + 600 > 1000) |
| FT11 | Files 700, 300, 200, 100 MB | Batches [700, 300] [200, 100] | ✅ PASS | B1, first-fit by largest first |
| FT12 | Batch with one 1.3 GB .zip | Zip rejected, others uploaded | ✅ PASS | B2 |
| FT13 | Download 1 GB file, then compare | Byte-identical to the original | ✅ PASS (logic) | L3 |
| FT14 | Damage phone A, log in on phone X | File downloads and decrypts | ✅ PASS | L4. The key comes from the password, not the device |
| FT15 | Server `max_file_mb` = 100, client = 1000 | 413 shown nicely | ✅ PASS | U2. This is also why config and docs must change together |
| FT16 | One host has only 500 MB free | Next host chosen | ✅ PASS | P2 |
| FT17 | Night host off during its night window mid-transfer | No penalty, retried later | ✅ PASS | P4, invariant 3 |
| FT18 | Corrupt one leaf on a host | Spot-check fails, repair starts | ✅ PASS | L1/L2 |
| FT19 | Wi-Fi drop at 90% (single PUT) | Upload fails, restart | ⚠️ PASS but bad UX | U7. The chunked upload (U8) fixes this |
| FT20 | Staging deleted after 3 copies | Staging folder empty | ✅ PASS | Invariant 5 |

---

## 4. Non-functional tests (theoretical estimates)

Assumptions: a mid-range phone with AES-GCM at 150–300 MB/s and gzip at 30–80 MB/s in the browser, and venue Wi-Fi at an effective 5–20 MB/s. **These are estimates, not measurements.**

| Test | Requirement | Estimate | Verdict |
|---|---|---|---|
| NF1 Memory | The phone tab's peak RAM stays under about 200 MB for a 1 GB file | With the two-pass Blob design, RAM ≈ a few MB per chunk plus stream buffers | ✅ Expected to pass. ❌ **It fails if any code does `await file.arrayBuffer()` on the whole file** |
| NF2 Temporary disk | The phone needs free space for the Blobs | Up to about 2 GB (compressed Blob + encrypted Blob) | ⚠️ Risk on low-storage phones. Show the space needed up front |
| NF3 Compression time | 1 GB of text | 13–35 s | ⚠️ Acceptable with a progress bar |
| NF4 Encryption time | 1 GB | 4–7 s | ✅ |
| NF5 Upload time A→C | 1 GB over Wi-Fi | 50 s – 3.5 min | ⚠️ Too slow for a live demo. Demo with about 50 MB and *state* the 1 GB limit |
| NF6 Replication C→B×3 | 3 GB total | 2.5 – 10 min | ⚠️ At demo speed 360 this is 15–60 simulated hours. Copies will be `pending` for a long stretch of the "day" |
| NF7 Spot-check cost | Each check reads the same small amount whatever the file size | 4 KB plus about 20×32 B of proof | ✅ |
| NF8 Merkle build on C | One pass over 1 GB | About 3–8 s of SHA-256 on a laptop | ✅ It must stream from disk, not load into RAM |
| NF9 Coordinator disk | Staging holds the file until 3 copies exist | 1 GB per in-flight file | ⚠️ Cap concurrent big uploads (suggest 2) |
| NF10 Host disk | Old-Phone-F stores 1 GB per file | Depends on the device | ⚠️ P2 handles it, but coverage may drop (P3) |
| NF11 Repair time | Re-copying 1 GB | About the same as NF6 per copy | ⚠️ Lost-copy windows get longer |
| NF12 Privacy | The server sees only ciphertext, the encrypted name and sizes | Unchanged | ✅ Invariant 1 holds. Note: the server still sees the **approximate size** (as today) |
| NF13 Offline | No CDN or library added | `CompressionStream` and Web Crypto are built into the browser | ✅ |
| NF14 Portability | `provider/` stays stdlib-only and must write a 1 GB body in a streaming way | Provider writes in a streaming loop | ✅ if streamed, ❌ if it does `body = read()` all at once |
| NF15 Accessibility | Progress is shown as text and %, not colour alone | UI requirement | ✅ if built that way |
| NF16 Resilience | The coordinator survives a 1 GB upload being aborted | It deletes the partial staging file | ✅ if cleanup exists. **Add a test for this** |

---

## 5. Summary

| | Count |
|---|---|
| Decision cases listed | 54 |
| Functional tests | 20 (19 ✅, 1 ⚠️ UX) |
| Non-functional tests | 16 (8 ✅, 8 ⚠️ risk) |
| RED-zone changes needed | **0**. BZ1 already supports 1 GB (F1) |
| YELLOW changes | `max_file_mb`, docs, web-app streaming and batching, provider/coordinator streaming I/O, optional additive chunked upload |

**The three biggest risks:**
1. Code that loads the whole file into memory (NF1, NF14).
2. Slow replication at demo clock speed (NF6).
3. Wi-Fi drops with a single PUT (FT19).

---

## 6. To make these results real (after the change is built)

```powershell
python -m unittest discover -s webcrypto -p "test_*.py"
python -m unittest discover -s coordinator -p "test_*.py"
python -m unittest discover -s provider -p "test_*.py"
python tests\e2e_test.py
```

Then add real tests for FT5, FT6, FT10–FT12, NF1 (watch the tab's memory in DevTools) and NF16. Replace every "theoretical" verdict above with the measured one.
