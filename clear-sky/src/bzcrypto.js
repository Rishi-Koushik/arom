// Backslash Zero browser crypto (module 05). CONTRACT §13 (keys + BZ1) and §14 (receipts).
// Web Crypto + CompressionStream only: no libraries, no CDN. Keys live in memory only; never log them.

export const DEFAULTS = { iterations: 600000, chunkSize: 1048576 };

const enc = new TextEncoder();
const dec = new TextDecoder();
const MAGIC = [0x42, 0x5a, 0x31, 0x00];
const NAME_AAD = enc.encode("bz/name/v1");
const NO_COMPRESS = new Set(["jpg", "jpeg", "png", "gif", "webp", "mp4", "mkv", "mp3", "zip", "rar", "7z", "gz"]);

function subtle() {
  if (!globalThis.crypto || !crypto.subtle) {
    throw new Error("Web Crypto is unavailable: open this page over https:// or http://localhost (secure context).");
  }
  return crypto.subtle;
}

// ---------------------------------------------------------------- encoding helpers
export function hexToBytes(hex) {
  if (hex.length % 2) throw new Error("bad hex");
  const out = new Uint8Array(hex.length / 2);
  for (let i = 0; i < out.length; i++) out[i] = parseInt(hex.substr(i * 2, 2), 16);
  return out;
}
export function bytesToHex(b) {
  return Array.from(b, (x) => x.toString(16).padStart(2, "0")).join("");
}
export function b64encode(bytes) {
  let s = "";
  for (let i = 0; i < bytes.length; i += 0x8000) s += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
  return btoa(s);
}
export function b64decode(b64) {
  const s = atob(b64);
  const out = new Uint8Array(s.length);
  for (let i = 0; i < s.length; i++) out[i] = s.charCodeAt(i);
  return out;
}
function concat(parts) {
  const n = parts.reduce((a, p) => a + p.length, 0);
  const out = new Uint8Array(n);
  let o = 0;
  for (const p of parts) { out.set(p, o); o += p.length; }
  return out;
}
function u32be(i) {
  return new Uint8Array([(i >>> 24) & 255, (i >>> 16) & 255, (i >>> 8) & 255, i & 255]);
}
async function toBytes(blobOrBytes) {
  if (blobOrBytes instanceof Uint8Array) return blobOrBytes;
  if (blobOrBytes instanceof ArrayBuffer) return new Uint8Array(blobOrBytes);
  return new Uint8Array(await blobOrBytes.arrayBuffer());
}

// ---------------------------------------------------------------- ids, salts, keys
export function newFileId() {
  return bytesToHex(crypto.getRandomValues(new Uint8Array(16)));
}
export function newUserSalt() {
  return b64encode(crypto.getRandomValues(new Uint8Array(16)));
}

async function hkdfBits(baseKey, info, salt = new Uint8Array(0)) {
  const bits = await subtle().deriveBits({ name: "HKDF", hash: "SHA-256", salt, info: enc.encode(info) }, baseKey, 256);
  return new Uint8Array(bits);
}

export async function deriveUserKeys(password, saltB64, iterations = DEFAULTS.iterations, { exportEnc = false } = {}) {
  const pw = await subtle().importKey("raw", enc.encode(password.normalize("NFKC")), "PBKDF2", false, ["deriveBits"]);
  const master = new Uint8Array(await subtle().deriveBits(
    { name: "PBKDF2", hash: "SHA-256", salt: b64decode(saltB64), iterations }, pw, 256));
  const masterKey = await subtle().importKey("raw", master, "HKDF", false, ["deriveBits"]);
  master.fill(0);
  const authKey = await hkdfBits(masterKey, "bz/auth/v1");
  const encRaw = await hkdfBits(masterKey, "bz/enc/v1");
  const encKey = await subtle().importKey("raw", encRaw, "HKDF", false, ["deriveBits"]); // non-extractable
  const encKeyB64 = exportEnc ? b64encode(encRaw) : undefined; // only for a recovery kit the user saves
  encRaw.fill(0);
  const authKeyB64 = b64encode(authKey);
  authKey.fill(0);
  return exportEnc ? { authKeyB64, encKey, encKeyB64 } : { authKeyB64, encKey };
}

// Recovery kit (same JSON as tests/bzcli.py recovery-kit): turn its enc_key_b64 back into the encryption key.
export async function importEncKey(encKeyB64) {
  const raw = b64decode(encKeyB64);
  if (raw.length !== 32) throw new Error("not a Backslash Zero key");
  const k = await subtle().importKey("raw", raw, "HKDF", false, ["deriveBits"]);
  raw.fill(0);
  return k;
}

export async function fileKeyBytes(encKey, fileId) {
  const salt = hexToBytes(fileId);
  if (salt.length !== 16) throw new Error("fileId must be 32 hex characters");
  return hkdfBits(encKey, "bz/file/v1", salt);
}

// Owner's read key for one file (CONTRACT-CHANGES #5). Send readHash as X-Read-Hash on upload; show readKey
// (hex) as X-Read-Key to fetch a copy straight from a host when the coordinator is down.
export async function readKeyHex(encKey, fileId) {
  const fk = await subtle().importKey("raw", await fileKeyBytes(encKey, fileId), "HKDF", false, ["deriveBits"]);
  return bytesToHex(await hkdfBits(fk, "bz/read/v1"));
}
export async function readHashHex(encKey, fileId) {
  const rk = hexToBytes(await readKeyHex(encKey, fileId));
  return bytesToHex(new Uint8Array(await subtle().digest("SHA-256", rk)));
}

function aesKey(raw) {
  return subtle().importKey("raw", raw, "AES-GCM", false, ["encrypt", "decrypt"]);
}

// ---------------------------------------------------------------- names
export async function encryptName(name, fileKeyRaw) {
  const nonce = crypto.getRandomValues(new Uint8Array(12));
  const ct = new Uint8Array(await subtle().encrypt({ name: "AES-GCM", iv: nonce, additionalData: NAME_AAD },
    await aesKey(fileKeyRaw), enc.encode(name)));
  return b64encode(concat([nonce, ct]));
}

export async function decryptName(encNameB64, fileKeyRaw) {
  const raw = b64decode(encNameB64);
  try {
    const pt = await subtle().decrypt({ name: "AES-GCM", iv: raw.subarray(0, 12), additionalData: NAME_AAD },
      await aesKey(fileKeyRaw), raw.subarray(12));
    return dec.decode(pt);
  } catch {
    throw new Error("BZ1: authentication failed (name)");
  }
}

// ---------------------------------------------------------------- compression
function shouldCompress(name) {
  const i = name.lastIndexOf(".");
  return !NO_COMPRESS.has(i >= 0 ? name.slice(i + 1).toLowerCase() : "");
}
async function gzipBytes(bytes) {
  const stream = new Blob([bytes]).stream().pipeThrough(new CompressionStream("gzip"));
  return new Uint8Array(await new Response(stream).arrayBuffer());
}
async function gunzipBytes(bytes) {
  const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip"));
  return new Uint8Array(await new Response(stream).arrayBuffer());
}

// ---------------------------------------------------------------- BZ1 container
function makeHeader(flags, chunkSize, plainLen, chunkCount) {
  const h = new Uint8Array(32);
  h.set(MAGIC, 0);
  h[4] = 1;
  h[5] = flags;
  const dv = new DataView(h.buffer);
  dv.setUint32(8, chunkSize);
  dv.setUint32(12, Math.floor(plainLen / 2 ** 32));
  dv.setUint32(16, plainLen >>> 0);
  dv.setUint32(20, chunkCount);
  return h;
}

export async function encryptFile(fileOrBlob, encKey, fileId, { chunkSize = DEFAULTS.chunkSize, compress = "auto", onProgress } = {}) {
  const name = fileOrBlob.name || "file";
  const doCompress = compress === "auto" ? shouldCompress(name) : !!compress;
  const raw = await toBytes(fileOrBlob);
  onProgress?.({ phase: "compress", done: 0, total: raw.length });
  const plain = doCompress ? await gzipBytes(raw) : raw;
  onProgress?.({ phase: "compress", done: raw.length, total: raw.length });

  const count = Math.max(1, Math.ceil(plain.length / chunkSize));
  const header = makeHeader(doCompress ? 1 : 0, chunkSize, plain.length, count);
  const fkRaw = await fileKeyBytes(encKey, fileId);
  const key = await aesKey(fkRaw);
  const parts = [header];
  for (let i = 0; i < count; i++) {
    const nonce = crypto.getRandomValues(new Uint8Array(12));
    const chunk = plain.subarray(i * chunkSize, Math.min(plain.length, (i + 1) * chunkSize));
    const ct = await subtle().encrypt({ name: "AES-GCM", iv: nonce, additionalData: concat([header, u32be(i)]) }, key, chunk);
    parts.push(nonce, new Uint8Array(ct));
    onProgress?.({ phase: "encrypt", done: i + 1, total: count });
  }
  const blob = new Blob(parts, { type: "application/octet-stream" });
  const encName = await encryptName(name, fkRaw);
  fkRaw.fill(0);
  return { blob, sha256Hex: await sha256Hex(blob), encName, size: blob.size, compressed: doCompress };
}

export async function decryptWithFileKey(blob, fileKeyRaw, encName) {
  const buf = await toBytes(blob);
  if (buf.length < 32) throw new Error("BZ1: too short");
  const header = buf.subarray(0, 32);
  for (let i = 0; i < 4; i++) if (header[i] !== MAGIC[i]) throw new Error("BZ1: bad magic");
  if (header[4] !== 1) throw new Error(`BZ1: unsupported version ${header[4]}`);
  const flags = header[5];
  const dv = new DataView(buf.buffer, buf.byteOffset, 32);
  const chunkSize = dv.getUint32(8);
  const plainLen = dv.getUint32(12) * 2 ** 32 + dv.getUint32(16);
  const count = dv.getUint32(20);
  if (chunkSize === 0 || count !== Math.max(1, Math.ceil(plainLen / chunkSize))) throw new Error("BZ1: inconsistent header");
  if (buf.length !== 32 + count * 28 + plainLen) throw new Error("BZ1: length doesn't match the header");
  const key = await aesKey(fileKeyRaw);
  const headerCopy = buf.slice(0, 32);
  const out = [];
  let pos = 32;
  for (let i = 0; i < count; i++) {
    const n = i < count - 1 ? chunkSize : plainLen - (count - 1) * chunkSize;
    const nonce = buf.subarray(pos, pos + 12);
    const ct = buf.subarray(pos + 12, pos + 12 + n + 16);
    pos += 12 + n + 16;
    try {
      out.push(new Uint8Array(await subtle().decrypt({ name: "AES-GCM", iv: nonce, additionalData: concat([headerCopy, u32be(i)]) }, key, ct)));
    } catch {
      throw new Error("BZ1: authentication failed");
    }
  }
  let plain = concat(out);
  if (flags & 1) plain = await gunzipBytes(plain);
  const name = encName ? await decryptName(encName, fileKeyRaw) : null;
  return { blob: new Blob([plain]), name };
}

export async function decryptFile(blob, encKey, fileId, encName) {
  const fk = await fileKeyBytes(encKey, fileId);
  try {
    return await decryptWithFileKey(blob, fk, encName);
  } finally {
    fk.fill(0);
  }
}

// ---------------------------------------------------------------- hashing + receipts
export async function sha256Hex(blobOrBytes) {
  return bytesToHex(new Uint8Array(await subtle().digest("SHA-256", await toBytes(blobOrBytes))));
}

export async function verifyReceipt(receiptCanonical, sigB64, publicJwk) {
  try {
    const key = await subtle().importKey("jwk", { kty: "EC", crv: "P-256", x: publicJwk.x, y: publicJwk.y, ext: true },
      { name: "ECDSA", namedCurve: "P-256" }, false, ["verify"]);
    const sig = b64decode(sigB64);
    if (sig.length !== 64) return false;
    // Verify the EXACT canonical string's UTF-8 bytes; never re-serialize JSON (CONTRACT §14).
    return await subtle().verify({ name: "ECDSA", hash: "SHA-256" }, key, sig, enc.encode(receiptCanonical));
  } catch {
    return false;
  }
}
