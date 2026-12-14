# Module 05: Browser crypto library (+ Python reference)

| | |
|---|---|
| **Model** | Opus 5.5 |
| **Effort** | high |
| **Priority** | Core |
| **Time budget** | 2–2.5 h |
| **Depends on** | `CONTRACT.md` §13 and §14 only |

## Read first
1. `../README.md`
2. `../CONTRACT.md` §4, **§13 (keys + BZ1 container + test vectors)**, **§14 (receipts)**

## Your job
All cryptography that runs in the user's browser. The server must never see the password, keys or plaintext.

You also write a **Python reference implementation** of the same format. Module 10 uses it to test the whole system without a browser, and it proves both sides agree byte for byte.

## You own
- **`webcrypto/bzcrypto.js`:** an ES module using only Web Crypto + `CompressionStream`/`DecompressionStream`. No libraries, no CDN.
- **`webcrypto/test.html`:** a self-test page that opens from the coordinator at `/webcrypto/test.html`.
- **`webcrypto/test-vectors.json`**
- **`webcrypto/__init__.py`**, **`webcrypto/reference/__init__.py`**, **`webcrypto/reference/bz_reference.py`**, **`webcrypto/reference/test_reference.py`**

## JS API (module 06 builds against exactly this; don't rename)
```js
export function newFileId(): string                               // 32 lowercase hex (crypto.getRandomValues)
export function newUserSalt(): string                             // base64 of 16 random bytes
export async function deriveUserKeys(password, saltB64)           // → { authKeyB64: string, encKey: CryptoKey }
   // master = PBKDF2-SHA256(NFKC(password), salt, 600000, 256 bits)
   // authKey/encKey via HKDF (§13); encKey is imported as a NON-extractable HKDF base key
export async function fileKeyBytes(encKey, fileId): Promise<Uint8Array>   // raw 32 bytes (for share links)
export async function encryptFile(fileOrBlob, encKey, fileId, { chunkSize = 1048576, compress = "auto", onProgress } = {})
   // → { blob: Blob /* BZ1 */, sha256Hex: string, encName: string, size: number, compressed: boolean }
export async function decryptFile(blob, encKey, fileId, encName)            // → { blob: Blob, name: string }
export async function decryptWithFileKey(blob, fileKeyRaw, encName)          // share-link path → { blob, name }
export async function encryptName(name, fileKeyRaw) / decryptName(encNameB64, fileKeyRaw)
export async function sha256Hex(blobOrBytes): Promise<string>
export async function verifyReceipt(receiptCanonical, sigB64, publicJwk): Promise<boolean>   // ECDSA P-256 SHA-256, raw r||s
export const DEFAULTS = { iterations: 600000, chunkSize: 1048576 }
```

## Implementation notes
- **Keys:**
  - `fileKey = HKDF(encKey, salt = hex→16 bytes of fileId, info "bz/file/v1")`, via `deriveBits(256)`, then `importKey("raw", …, "AES-GCM", false, ["encrypt","decrypt"])`.
  - Info strings are UTF-8 bytes.
  - Empty HKDF salt = a zero-length `Uint8Array`. It's equivalent to RFC 5869's zero salt.
- **Compression:** `compress: "auto"` skips files whose extension is in CONTRACT §13's list.
- **Encryption order:**
  - compress fully first (collect the `Uint8Array` pieces) to learn `plain_len`, because it's in the header and the header is part of every chunk's AAD
  - then encrypt chunk by chunk: random 12-byte nonce per chunk, `AAD = header || u32be(i)`
  - build the result as a `Blob` of parts; don't concatenate into one giant buffer
- **Decryption:**
  - check the magic and version
  - check that `chunk_count` and the lengths are consistent
  - decrypt every chunk (a GCM failure → throw `Error("BZ1: authentication failed")`)
  - then gunzip if flag bit0 is set
- **Progress:** report `onProgress({phase: "compress" | "encrypt", done, total})`.
- **Keys stay in memory:** never log key material or put it in storage.
- **Receipts:** verify over the **exact** `receiptCanonical` string's UTF-8 bytes. Never re-serialize JSON (CONTRACT §14).

## Python reference (`webcrypto/reference/bz_reference.py`; uses `cryptography` + `gzip`)
- The same functions: `derive_user_keys(password, salt_b64)`, `file_key(enc_key, file_id)`, `encrypt(data, enc_key, file_id, name, compress=None, nonce_fn=os.urandom)`, `decrypt(container, enc_key, file_id, enc_name)`.
- `nonce_fn` exists so tests can make deterministic vectors.
- CLI: `python -m webcrypto.reference.bz_reference encrypt|decrypt ...` (document the flags in Status).
- **`test_reference.py`:**
  - CONTRACT §13 KDF vector
  - round trips for sizes 0, 1, 1048575, 1048576, 1048577 and 5 MB
  - a flipped byte → failure
  - truncation (drop the last chunk) → failure
  - a changed header → failure

## `test-vectors.json`
Generate it with the Python reference using a **fixed** nonce function:
- the KDF vector from CONTRACT §13
- for 3 small payloads (empty, `"hello \\0"`, 3000 bytes of `i % 251`), give: `file_id`, `name`, `container_hex`, `enc_name`, `sha256`

`test.html` must **decrypt these Python-made containers in the browser** and match the plaintext. That's the cross-language check.

## `test.html`
- One button that runs everything and prints PASS/FAIL lines:
  - the KDF vector
  - cross-language vectors
  - browser round trips (the same sizes as above, plus a 20 MB file with timing)
  - tamper detection
  - receipt verification against a known-good signed sample (made with Python `cryptography`, stored in `test-vectors.json`)
- It must work served from the coordinator, which is an http origin on a LAN IP.
  - **Watch out:** `crypto.subtle` is only available in **secure contexts**: https or `localhost`.
  - On a LAN IP over plain http it is **undefined**.
  - **Detect this and show a clear message** with the fixes (see below), plus the same fixes in your Status section.
  - Module 10 must pick one fix for the demo.

  **Fixes for a non-secure LAN origin:**
  - **(a)** Open the app via `http://localhost:8000` on the coordinator laptop.
  - **(b)** In Chrome, enable the `chrome://flags/#unsafely-treat-insecure-origin-as-secure` flag for `http://<lan-ip>:8000`.
  - **(c)** Run uvicorn with a self-signed certificate.

## Definition of done
CONTRACT §17, plus:
- Python and the browser decrypt each other's output
- the KDF vector matches exactly

## Status (built 3 Dec 2026)
- **Works:**
  - `bzcrypto.js` implements exactly the JS API above.
  - `reference/bz_reference.py` is the same format in Python.
  - The CONTRACT §13 KDF vector matches in **both** languages.
  - Python containers decrypt in the browser (`test.html`), and a browser-made container decrypted in Python byte for byte (checked by hand on 3 Dec).
  - Receipts verify in the browser.
  - `test.html` shows a clear warning with fixes (a)/(b)/(c) when the page isn't a secure context.
- **Browser results** (`/webcrypto/test.html?auto`, Chromium, 3 Dec): **28/28 PASS**. PBKDF2 600k ≈ 134 ms; 20 MB encrypt 148 ms, decrypt 66 ms.
- **Python CLI:**
  - `python -m webcrypto.reference.bz_reference keys|encrypt|decrypt --password P --salt B64 ...`
  - `encrypt`/`decrypt` take `--in`, `--out` and `--file-id`; `decrypt` also takes `--enc-name`.
  - Regenerate `test-vectors.json` with `python -m webcrypto.reference.make_vectors`.
- **Not done / known issues:**
  - `encryptFile` reads the whole file into memory. That's fine up to the 100 MB limit.
  - Secure-context decision for other laptops: `python run.py --https`, or use `localhost` on the coordinator laptop.
- **How to test:** `python -m unittest discover -s webcrypto -p "test_*.py"` (9 tests) and open `/webcrypto/test.html?auto`.
