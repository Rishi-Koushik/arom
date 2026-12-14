/* Clear Sky: connection to the real network (coordinator + hosts).
   - The password never leaves this device. It is stretched here (PBKDF2 600k) into an auth key, which signs you in,
     and an encryption key, which stays in memory only (never written to storage).
   - Files are locked here with bzcrypto.js before upload; the coordinator and hosts only see ciphertext.
   - A location record (which hosts hold which file) is kept on this device so downloads still work
     straight from the hosts when the coordinator is down (CONTRACT-CHANGES #5). */

const NET = {
  encKey: null,      // CryptoKey, memory only
  kit: null,         // { auth_key_b64, enc_key_b64 } for the recovery kit, memory only
  providers: {},     // provider_id -> ProviderInfo (from /api/providers)
  clock: null,       // { sim_now, ... }
  online: null,      // last known reachability of the coordinator
  es: null,
};
/* A1: "inside Tauri" is true on Android too, but the desktop-only Rust (network start, DPAPI, folders) is not there.
   IS_ANDROID / DESKTOP_APP tell a phone from the laptop app. */
const IS_ANDROID = /Android/i.test(navigator.userAgent);
const DESKTOP_APP = !!(window.__TAURI__ && window.__TAURI__.core) && !IS_ANDROID;
/* The public network on Oracle Cloud (ORACLE-SETUP.md), for every device, on any Wi-Fi or mobile data. Hosts connect
   out to it too, so nobody needs to be on the same network. Another address can be picked under Network → Change. */
const DEFAULT_SERVER = "https://129-203-105-94.sslip.io";

function netServer() {
  try { return (localStorage.getItem("bz-server") || DEFAULT_SERVER).replace(/\/+$/, ""); } catch { return DEFAULT_SERVER; }
}
function setNetServer(url) {
  url = String(url || "").trim().replace(/\/+$/, "");
  if (!/^https?:\/\/[^\s/]+(:\d+)?$/i.test(url)) throw new Error("Use an address like https://129-203-105-94.sslip.io");
  try { if (url === DEFAULT_SERVER) localStorage.removeItem("bz-server"); else localStorage.setItem("bz-server", url); } catch { /* memory only */ }
  return url;
}

function bzc() {
  if (window.BZC) return Promise.resolve(window.BZC);
  return new Promise((ok) => window.addEventListener("bzc-ready", () => ok(window.BZC), { once: true }));
}

class NetError extends Error {
  constructor(status, code, message, extra = {}) { super(message); this.status = status; this.code = code; Object.assign(this, extra); }
}

async function api(path, { method = "GET", body, auth = true, raw = false, signal } = {}) {
  const headers = {};
  if (auth && S.net && S.net.token) headers.Authorization = "Bearer " + S.net.token;
  if (body !== undefined && !(body instanceof Blob)) { headers["Content-Type"] = "application/json"; body = JSON.stringify(body); }
  let r;
  try { r = await fetch(netServer() + path, { method, headers, body, signal }); }
  catch (e) {
    if (e.name === "AbortError") throw e;
    NET.online = false;
    throw new NetError(0, "OFFLINE", "Can't reach the Clear Sky network at " + netServer());
  }
  NET.online = true;
  if (!r.ok) {
    let j = {};
    try { j = await r.json(); } catch { /* not JSON */ }
    const err = (j && j.error) || {};
    if (r.status === 401 && auth && S.net && S.net.token) netSessionExpired();
    throw new NetError(r.status, err.code || "HTTP_" + r.status, err.message || "Request failed (" + r.status + ")", j);
  }
  if (raw) return r;
  if (r.status === 204) return null;
  return r.json();
}

/* ---------- account ---------- */
const accountName = (email) => String(email || "").trim().toLowerCase();

async function sha256Text(t) {
  const h = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(t));
  return [...new Uint8Array(h)].map((x) => x.toString(16).padStart(2, "0")).join("");
}

async function netAdoptKeys(name, userId, token, salt, keys) {
  NET.encKey = keys.encKey;
  NET.kit = { auth_key_b64: keys.authKeyB64, enc_key_b64: keys.encKeyB64 };
  // authCheck lets the app be unlocked offline (it's sha256 of the auth key: the same thing the server stores)
  const email = S.net && S.net.name === name ? S.net.email || null : null; // another account: forget the old email status
  S.net = Object.assign(S.net || {}, { server: netServer(), name, userId, token, salt, authCheck: await sha256Text(keys.authKeyB64), email });
  rememberSave();
}

/* ---------- stay signed in on this laptop (desktop app only; remember.rs seals the keys with Windows DPAPI) ---------- */
const stayOn = () => DESKTOP_APP && (!S.cfg || S.cfg.stay !== false);
function rememberSave() {
  if (!stayOn() || !NET.kit || !NET.kit.enc_key_b64 || !S.net) return;
  const secret = JSON.stringify({ name: S.net.name, auth_key_b64: NET.kit.auth_key_b64, enc_key_b64: NET.kit.enc_key_b64 });
  TAURI_CORE.invoke("remember_save", { secret }).catch(() => { /* not fatal: the password still works */ });
}
function rememberClear() { if (TAURI_CORE) TAURI_CORE.invoke("remember_clear").catch(() => {}); if (typeof bioDisable === "function" && IS_ANDROID) bioDisable(); }
/* Put saved keys back in memory (used by the laptop's "stay signed in" and by the phone's fingerprint unlock). */
async function applyKeys(k) {
  if (!k || k.name !== S.net.name || (await sha256Text(k.auth_key_b64 || "")) !== S.net.authCheck) { rememberClear(); return false; }
  const C = await bzc();
  NET.encKey = await C.importEncKey(k.enc_key_b64);
  NET.kit = { auth_key_b64: k.auth_key_b64, enc_key_b64: k.enc_key_b64 };
  try { // a fresh session token, in case the old one expired
    const r = await api("/api/users/login", { method: "POST", auth: false, body: { name: S.net.name, auth_key: k.auth_key_b64 } });
    S.net.token = r.token;
  } catch { /* offline: files can still be downloaded straight from hosts */ }
  return true;
}
/* Reopening the app: put the saved keys back in memory, so no password is needed. */
async function rememberRestore() {
  if (!stayOn() || !S.net || NET.encKey) return false;
  const raw = await TAURI_CORE.invoke("remember_load").catch(() => null);
  if (!raw) return false;
  let k; try { k = JSON.parse(raw); } catch { return false; }
  return applyKeys(k);
}

/* ---------- fingerprint unlock (Android; Bio.kt seals the keys with a Keystore key that needs a fingerprint per use) ---------- */
const BIO = IS_ANDROID && window.AROMBio ? window.AROMBio : null;
const bioAvailable = () => { try { return !!BIO && BIO.available(); } catch { return false; } };
const bioBlob = () => { try { return localStorage.getItem("bz-bio"); } catch { return null; } };
const bioOn = () => bioAvailable() && !!bioBlob() && !!(S.cfg && S.cfg.bioOn);
let bioSeq = 0; const bioWait = {};
window.__bioCb = (id, ok, data) => { const w = bioWait[id]; if (!w) return; delete bioWait[id]; ok ? w.ok(data) : w.fail(new Error(data)); };
const bioCall = (fn, arg) => new Promise((ok, fail) => { const id = "b" + (++bioSeq); bioWait[id] = { ok, fail }; try { BIO[fn](id, arg); } catch (e) { delete bioWait[id]; fail(e); } });
async function bioEnable() {
  if (!NET.kit || !NET.kit.enc_key_b64 || !S.net) throw new Error("Unlock with your password first.");
  const blob = await bioCall("seal", JSON.stringify({ name: S.net.name, auth_key_b64: NET.kit.auth_key_b64, enc_key_b64: NET.kit.enc_key_b64 }));
  localStorage.setItem("bz-bio", blob); S.cfg.bioOn = true; save();
}
function bioDisable() { try { localStorage.removeItem("bz-bio"); } catch { /* fine */ } if (BIO) { try { BIO.clear(); } catch { /* fine */ } } if (S.cfg) S.cfg.bioOn = false; }
const bioVerify = () => (bioAvailable() ? bioCall("verify", "") : Promise.reject(new Error("no fingerprint")));
async function bioRestore() {
  if (!bioOn() || !S.net || NET.encKey) return false;
  const secret = await bioCall("open", bioBlob());
  let k; try { k = JSON.parse(secret); } catch { return false; }
  return applyKeys(k);
}

async function accountSignup(email, password) {
  const C = await bzc(), name = accountName(email), salt = C.newUserSalt();
  const keys = await C.deriveUserKeys(password, salt, undefined, { exportEnc: true });
  const r = await api("/api/users/register", { method: "POST", auth: false, body: { name, salt, auth_key: keys.authKeyB64 } });
  await netAdoptKeys(name, r.user_id, r.token, salt, keys);
  return r;
}

async function accountLogin(email, password) {
  const C = await bzc(), name = accountName(email);
  const { salt } = await api("/api/users/salt?name=" + encodeURIComponent(name), { auth: false });
  const keys = await C.deriveUserKeys(password, salt, undefined, { exportEnc: true });
  const r = await api("/api/users/login", { method: "POST", auth: false, body: { name, auth_key: keys.authKeyB64 } });
  await netAdoptKeys(name, r.user_id, r.token, salt, keys);
  return r;
}

/* ---------- email verification (CONTRACT-CHANGES #7) ----------
   The network emails a 10-character code. Only the network's answer counts: nothing here marks an address verified.
   S.net.email = { verified, hint, required (uploads paused until verified), service (this network can send mail) }. */
async function emailStatus() {
  const me = await api("/api/users/me");
  S.net.email = { verified: !!me.email_verified, hint: me.email_hint || null, required: !!me.email_required, service: !!me.email_service, at: Date.now() };
  save();
  return S.net.email;
}
function emailStart(email) { return api("/api/users/email/start", { method: "POST", body: { email } }); }
async function emailVerify(code) {
  const r = await api("/api/users/email/verify", { method: "POST", body: { code } });
  S.net.email = Object.assign(S.net.email || {}, { verified: true, hint: r.email_hint || null, at: Date.now() });
  save();
  return r;
}
function emailErrText(x) {
  if (!x) return "Something went wrong.";
  return x.code === "OFFLINE" ? netErrText(x) : x.message || String(x); // the network's messages are written for people
}

/* Recovery kit: the JSON file from Profile → Recovery kit (same format as tests/bzcli.py recovery-kit). */
async function accountLoginWithKit(kit) {
  if (!kit || !kit.name || !kit.auth_key_b64 || !kit.enc_key_b64) throw new Error("That isn't a Clear Sky recovery kit.");
  const C = await bzc();
  const encKey = await C.importEncKey(kit.enc_key_b64);
  const r = await api("/api/users/login", { method: "POST", auth: false, body: { name: kit.name, auth_key: kit.auth_key_b64 } });
  await netAdoptKeys(kit.name, r.user_id, r.token, kit.salt, { encKey, authKeyB64: kit.auth_key_b64, encKeyB64: kit.enc_key_b64 });
  return r;
}

/* Reopening the app: the token is still saved, but the encryption key needs the password again. */
async function accountUnlock(password) {
  const C = await bzc();
  const keys = await C.deriveUserKeys(password, S.net.salt, undefined, { exportEnc: true });
  if ((await sha256Text(keys.authKeyB64)) !== S.net.authCheck) throw new Error("That password doesn't match this account.");
  NET.encKey = keys.encKey;
  NET.kit = { auth_key_b64: keys.authKeyB64, enc_key_b64: keys.encKeyB64 };
  rememberSave();
  try { // refresh the session token if the network is up (the old one may have expired)
    const r = await api("/api/users/login", { method: "POST", auth: false, body: { name: S.net.name, auth_key: keys.authKeyB64 } });
    S.net.token = r.token;
  } catch { /* offline: files can still be downloaded straight from hosts */ }
}

function recoveryKitJson() {
  if (!NET.kit || !NET.kit.enc_key_b64) return null;
  return JSON.stringify({ what: "Clear Sky recovery kit. Anyone with this file can open your files. Keep it offline.",
    name: S.net.name, server: netServer(), user_id: S.net.userId, salt: S.net.salt,
    auth_key_b64: NET.kit.auth_key_b64, enc_key_b64: NET.kit.enc_key_b64 }, null, 2);
}

function netSessionExpired() { /* the next unlock refreshes it; nothing to do mid-request */ }

function netForget() {
  NET.encKey = null; NET.kit = null; NET.providers = {}; NET.started = false;
  netStopEvents();
  rememberClear();
  try { localStorage.removeItem("bz-locations"); localStorage.removeItem("bz-locations-since"); } catch { /* fine */ }
}

/* ---------- location record (on this device) ---------- */
function locRead() { try { return JSON.parse(localStorage.getItem("bz-locations")) || {}; } catch { return {}; } }
function locWrite(m) { try { localStorage.setItem("bz-locations", JSON.stringify(m)); } catch { /* storage full or blocked */ } }
function recordLocations(infos) {
  const m = locRead();
  for (const f of infos) {
    const holders = (f.holders || []).filter((h) => h.url).map((h) => ({ provider_id: h.provider_id, name: h.name, url: h.url }));
    m[f.file_id] = { holders: holders.length ? holders : (m[f.file_id] || {}).holders || [], enc_name: f.enc_name, sha256: f.sha256 };
  }
  locWrite(m);
}
function forgetLocation(fid) { const m = locRead(); delete m[fid]; locWrite(m); }

/* ---------- files ---------- */
async function nameOf(info) {
  const C = await bzc();
  try { return await C.decryptName(info.enc_name, await C.fileKeyBytes(NET.encKey, info.file_id)); }
  catch { return null; }
}

function applyInfo(f, info) {
  f.status = info.status;
  f.copies = info.good_copies;
  f.onlineCopies = info.online_copies_now;
  f.holders = (info.holders || []).map((h) => ({ id: h.provider_id, name: h.name, type: h.device_type, rs: h.replica_status, st: h.status, sched: h.scheduled_now }));
}

/* Pull the file list from the coordinator and merge it into S.files (local-only bits such as trash are kept). */
async function syncFiles() {
  if (!NET.encKey || !S.net) return false;
  const { files } = await api("/api/files");
  recordLocations(files);
  const seen = new Set();
  for (const info of files) {
    seen.add(info.file_id);
    let f = S.files.find((x) => x.id === info.file_id);
    if (!f) {
      const name = (await nameOf(info)) || "Locked file";
      f = { id: info.file_id, name, size: info.size_cipher, at: Date.now(), cat: catOf(name), trashed: 0, net: true };
      S.files.push(f);
    }
    f.net = true;
    applyInfo(f, info);
  }
  S.files = S.files.filter((f) => !f.net || seen.has(f.id) || f.uploading);
  // trash older than 30 days is deleted for real
  for (const f of S.files.filter((x) => x.net && x.trashed && Date.now() - x.trashed > 30 * 864e5)) await deleteReal(f.id).catch(() => {});
  save();
  return true;
}

/* How many copies the network keeps of each file (CONTRACT-CHANGES #14: GET /api/status "replicas"). */
function copiesN() {
  if (NET.replicas > 0) return NET.replicas;
  const saved = +localStorageGetCS("cs-replicas");
  return saved > 0 ? saved : 3;
}
function localStorageGetCS(k) { try { return localStorage.getItem(k); } catch { return null; } }
function copiesText(n = copiesN()) { return n === 1 ? "1 copy" : `${n} copies`; }

async function refreshProviders() {
  const [{ providers }, clock, status] = await Promise.all([api("/api/providers", { auth: false }), api("/api/clock", { auth: false }),
    api("/api/status", { auth: false }).catch(() => null)]);
  NET.providers = Object.fromEntries(providers.map((p) => [p.provider_id, p]));
  if (status && status.replicas > 0) { NET.replicas = status.replicas; try { localStorage.setItem("cs-replicas", String(status.replicas)); } catch { /* fine */ } }
  NET.clock = Object.assign({ fetchedAt: Date.now() }, clock);
}

async function deleteReal(fid) {
  try { await api("/api/files/" + fid, { method: "DELETE" }); }
  catch (e) { if (e.status !== 404) throw e; }
  forgetLocation(fid);
  S.files = S.files.filter((f) => f.id !== fid);
  save();
}

/* Share links (CONTRACT-CHANGES #13). The link carries the file's own key after "#", which browsers never send,
   so the network only ever sees the token. The link isn't saved anywhere: a new one is made each time. */
async function shareLinkReal(fid) {
  const C = await bzc();
  const { share_token } = await api("/api/files/" + fid + "/share", { method: "POST" });
  const key = await C.fileKeyBytes(NET.encKey, fid);
  const k64 = C.b64encode(key).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  return `${netServer()}/#/share/${fid}/${k64}/${share_token}`;
}
async function shareOffReal(fid) { return (await api("/api/files/" + fid + "/share", { method: "DELETE" })).revoked; }

/* Upload: lock on this device, then send. onProgress(fraction 0..1, phase). Returns FileInfo. */
function uploadReal(file, { onProgress = () => {}, setAbort = () => {} } = {}) {
  return (async () => {
    const C = await bzc();
    const fid = C.newFileId();
    const enc = await C.encryptFile(file, NET.encKey, fid, {
      onProgress: (p) => onProgress(p.phase === "compress" ? 0.02 : 0.02 + 0.18 * (p.done / Math.max(1, p.total)), "lock"),
    });
    const readHash = await C.readHashHex(NET.encKey, fid);
    const info = await new Promise((ok, fail) => {
      const x = new XMLHttpRequest();
      x.open("PUT", netServer() + "/api/files/" + fid);
      x.setRequestHeader("Authorization", "Bearer " + S.net.token);
      x.setRequestHeader("Content-Type", "application/octet-stream");
      x.setRequestHeader("X-Enc-Name", enc.encName);
      x.setRequestHeader("X-SHA256", enc.sha256Hex);
      x.setRequestHeader("X-Read-Hash", readHash);
      x.upload.onprogress = (e) => { if (e.lengthComputable) onProgress(0.2 + 0.8 * (e.loaded / e.total), "send"); };
      x.onload = () => {
        let j = {}; try { j = JSON.parse(x.responseText); } catch { /* not JSON */ }
        if (x.status === 201) ok(j);
        else fail(new NetError(x.status, (j.error || {}).code || "HTTP_" + x.status, (j.error || {}).message || "Upload failed (" + x.status + ")"));
      };
      x.onerror = () => { NET.online = false; fail(new NetError(0, "OFFLINE", "Can't reach the Clear Sky network")); };
      x.onabort = () => fail(Object.assign(new Error("cancelled"), { name: "AbortError" }));
      setAbort(() => x.abort());
      x.send(enc.blob);
    });
    recordLocations([info]);
    return { info, fid, size: file.size };
  })();
}

async function readBody(r, onProgress, signal) {
  const total = +r.headers.get("Content-Length") || 0;
  if (!r.body || !total) return r.blob();
  const reader = r.body.getReader(), parts = [];
  let got = 0;
  for (;;) {
    if (signal && signal.aborted) { reader.cancel(); throw Object.assign(new Error("cancelled"), { name: "AbortError" }); }
    const { done, value } = await reader.read();
    if (done) break;
    parts.push(value); got += value.length; onProgress(0.85 * (got / total));
  }
  return new Blob(parts);
}

/* Download: through the coordinator; if it can't be reached, straight from the hosts in the location record. */
async function downloadReal(fid, { onProgress = () => {}, signal } = {}) {
  const C = await bzc();
  const loc = locRead()[fid] || {};
  let blob, via;
  try {
    const r = await api("/api/files/" + fid + "/blob", { raw: true, signal });
    via = r.headers.get("X-Served-By") || "network";
    if (NET.providers[via]) via = NET.providers[via].name; // a host's name reads better than its id
    blob = await readBody(r, onProgress, signal);
  } catch (e) {
    if (e.name === "AbortError") throw e;
    if (e.code !== "OFFLINE") throw e;
    ({ blob, via } = await downloadDirect(fid, loc, onProgress, signal));
  }
  if (loc.sha256 && (await C.sha256Hex(blob)) !== loc.sha256) throw new NetError(0, "BAD_COPY", "The copy failed its checksum, so it wasn't opened.");
  onProgress(0.9);
  const out = await C.decryptFile(blob, NET.encKey, fid, loc.enc_name);
  onProgress(1);
  return Object.assign(out, { via });
}

/* When the network's server is down: try the holders this device recorded, straight over the internet.
   Hosts that connect out through the network (relay://, CONTRACT-CHANGES #11) can't be reached this way, so they're
   skipped. Each holder gets a few seconds to answer, so an unreachable address can't stall the download. */
async function downloadDirect(fid, loc, onProgress, signal) {
  const C = await bzc();
  const key = await C.readKeyHex(NET.encKey, fid), tried = [];
  let relayed = 0;
  for (const h of loc.holders || []) {
    if (!/^https?:\/\//i.test(h.url || "")) { relayed++; continue; }
    const ctl = new AbortController(), stop = () => ctl.abort();
    if (signal) signal.addEventListener("abort", stop, { once: true });
    const timer = setTimeout(stop, 8000);
    try {
      const r = await fetch(h.url.replace(/\/+$/, "") + "/replicas/" + fid, { headers: { "X-Read-Key": key }, signal: ctl.signal });
      clearTimeout(timer);
      if (!r.ok) { tried.push(h.name + ": " + r.status); continue; }
      const blob = await readBody(r, onProgress, ctl.signal);
      if (loc.sha256 && (await C.sha256Hex(blob)) !== loc.sha256) { tried.push(h.name + ": bad copy"); continue; }
      return { blob, via: h.name + " (direct)" };
    } catch (e) {
      if (signal && signal.aborted) throw e;
      tried.push(h.name + ": unreachable");
    } finally { clearTimeout(timer); if (signal) signal.removeEventListener("abort", stop); }
  }
  throw new NetError(0, "OFFLINE", tried.length
    ? "The network is down and none of this file's hosts answered directly (" + tried.join("; ") + ")."
    : relayed ? "The network is down, and this file's hosts can only be reached through it. Try again when it's back."
    : "The network is down and this device has no record of where this file is kept.");
}

/* Verify: ask every host to prove it still has the file, then check the coordinator's signed receipt. */
async function verifyReal(fid) {
  const C = await bzc();
  const res = await api("/api/files/" + fid + "/verify", { method: "POST" });
  let receiptOk = false;
  try {
    const [rc, jwk] = await Promise.all([api("/api/files/" + fid + "/receipt"), api("/api/receipt-key", { auth: false })]);
    receiptOk = (await C.verifyReceipt(rc.receipt_canonical, rc.receipt_sig, jwk)) && JSON.parse(rc.receipt_canonical).file_id === fid;
  } catch { receiptOk = false; }
  return Object.assign(res, { receiptOk });
}

/* ---------- changes since last time + live events ---------- */
const NICE = {
  "repair.done": ["A lost copy was rebuilt", "ok"],
  "replica.failed": ["A copy needs attention", "warn"],
  "file.status": null,
  "replica.stored": null,
};
let catchUpRun = null; // one catch-up at a time, or the same changes get counted twice
function catchUp() {
  if (!catchUpRun) catchUpRun = catchUpOnce().finally(() => { catchUpRun = null; });
  return catchUpRun;
}
async function catchUpOnce() {
  if (!NET.encKey || !S.net) return;
  let since = null;
  try { since = localStorage.getItem("bz-locations-since"); } catch { /* fine */ }
  let more = true;
  while (more) {
    const r = await api("/api/location-changes" + (since === null ? "" : "?since=" + encodeURIComponent(since)));
    if (r.files && r.files.length) recordLocations(r.files);
    for (const c of r.changes || []) netActivity(c, since !== null);
    since = String(r.last_id); more = !!r.more;
    try { localStorage.setItem("bz-locations-since", since); } catch { /* fine */ }
  }
}

function netActivity(c, announce) {
  const f = S.files.find((x) => x.id === (c.data || {}).file_id);
  const fname = f ? f.name : "a file";
  const host = (NET.providers[(c.data || {}).provider_id] || {}).name || "a helper";
  let text = null, k = "";
  if (c.type === "replica.stored") { text = `A copy of ${fname} was stored on ${host}`; k = "ok"; }
  else if (c.type === "repair.done") { text = `A lost copy of ${fname} was rebuilt on ${host}`; k = "acc"; }
  else if (c.type === "replica.failed") { text = `A copy of ${fname} on ${host} failed a check (${c.data.status || "failed"})`; k = "warn"; }
  else if (c.type === "provider.moved") { text = `${(c.data || {}).name || "A helper"} has a new address on the network. Your copies there are fine.`; k = "acc"; } // #9
  else if (c.type === "file.status") {
    const st = c.data.status;
    S.lastStatus = S.lastStatus || {};
    if (S.lastStatus[c.data.file_id] === st) return; // the network re-sends the status after each copy; show changes only
    S.lastStatus[c.data.file_id] = st;
    text = st === "stored" ? `${fname} is kept as ${copiesText()}` : st === "staging" ? `${fname} is being placed on helpers` : st === "degraded" ? `${fname} lost a copy and is being repaired` : `${fname} is ${st}`;
    k = st === "stored" ? "ok" : st === "staging" ? "acc" : "warn";
  }
  if (!text) return;
  S.activity = [{ t: text, k, at: Date.parse(c.real_time) || Date.now() }, ...(S.activity || [])].slice(0, 30);
  if (announce && c.type === "repair.done") notify("Copy rebuilt", text, "acc");
  if (announce && c.type === "file.status" && (c.data.status === "degraded" || c.data.status === "lost")) notify("File needs attention", text, "warn");
}

let evTimer = null;
function netStartEvents(onChange) {
  netStopEvents();
  if (!window.EventSource) return;
  const es = new EventSource(netServer() + "/api/events");
  NET.es = es;
  const kick = () => {
    clearTimeout(evTimer);
    evTimer = setTimeout(async () => {
      try { await refreshProviders(); await catchUp(); await syncFiles(); onChange && onChange(); } catch { /* next event retries */ }
    }, 1200);
  };
  for (const t of ["file.status", "replica.stored", "replica.failed", "repair.done", "file.uploaded", "provider.status", "provider.state", "provider.moved"]) es.addEventListener(t, kick);
  es.onopen = () => { NET.online = true; };
  es.onerror = () => { NET.online = false; };
}
function netStopEvents() { if (NET.es) { NET.es.close(); NET.es = null; } clearTimeout(evTimer); }

function netErrText(e) {
  if (!e) return "Something went wrong.";
  if (e.code === "OFFLINE") return e.message + ". Check your internet connection and that the network address is right.";
  if (e.code === "NO_HOLDER_ONLINE") return (copiesN() === 1 ? "The helper holding this file isn't on right now." : `None of the ${copiesN()} helpers holding this file is on right now.`) + (e.next_online_sim ? " The next one is on at " + simTime(e.next_online_sim) + " (network time)." : "");
  return e.message || String(e);
}
function simTime(iso) {
  const d = new Date(iso);
  return isNaN(d) ? iso : d.toLocaleString("en-IN", { weekday: "short", hour: "2-digit", minute: "2-digit", hour12: false, timeZone: "Asia/Kolkata" });
}
/* The network's clock (it runs fast in demo mode). Returns { hour (0-24, fractional), day: "mon".."sun" } in IST. */
function simNow() {
  const c = NET.clock;
  let t = c && Date.parse(c.sim_now);
  if (!t) t = Date.now();
  else if (!c.paused && c.speed) t += (Date.now() - c.fetchedAt) * c.speed;
  const p = Object.fromEntries(new Intl.DateTimeFormat("en-GB", { timeZone: "Asia/Kolkata", weekday: "short", hour: "2-digit", minute: "2-digit", hourCycle: "h23" })
    .formatToParts(new Date(t)).map((x) => [x.type, x.value]));
  return { hour: +p.hour + +p.minute / 60, day: p.weekday.toLowerCase().slice(0, 3) };
}

/* ---------- desktop app (Tauri on Windows) ---------- */
const TAURI_CORE = DESKTOP_APP ? window.__TAURI__.core : null; // desktop only: Local page, DPAPI
