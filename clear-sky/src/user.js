/* Clear Sky: signed-in individual app.
   Pages: Profile · Storage · Protection, plus sheets for devices, recovery, help, trash.
   Files are locked on this device and kept on the network for real (api.js). There's no billing for now:
   the room you have is what the network's hosts have free. Sample files and the demo are labelled as such. */

/* ---------- extra icons ---------- */
Object.assign(I, {
  bell: '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M6 9a6 6 0 1 1 12 0c0 6 2.5 7.5 2.5 7.5h-17S6 15 6 9Z"/><path d="M10 20a2 2 0 0 0 4 0"/></svg>',
  plus: '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M12 5v14M5 12h14"/></svg>',
  search: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>',
  down: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M12 4v12m0 0-5-5m5 5 5-5M5 20h14"/></svg>',
  link: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1"/></svg>',
  trash: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3"/></svg>',
  restore: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M4 12a8 8 0 1 0 2.3-5.6L4 8.7M4 4v4.7h4.7"/></svg>',
  lock: '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><rect x="5" y="10" width="14" height="10" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3"/></svg>',
  key: '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><circle cx="8" cy="15" r="4"/><path d="m11 12 9-9m-4 4 3 3"/></svg>',
  device: '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><rect x="7" y="3" width="10" height="18" rx="2"/><path d="M11 18h2"/></svg>',
  laptop: '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><rect x="4" y="5" width="16" height="11" rx="1.5"/><path d="M2 19h20"/></svg>',
  card: '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 10h18M7 15h4"/></svg>',
  help: '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><circle cx="12" cy="12" r="9"/><path d="M9.5 9.5a2.5 2.5 0 1 1 3.5 2.3c-.7.3-1 .9-1 1.7M12 17h.01"/></svg>',
  backup: '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M7 18a5 5 0 1 1 .9-9.9A6 6 0 0 1 19 10a4 4 0 0 1-1 7.9"/><path d="M12 13v8m0-8-3 3m3-3 3 3"/></svg>',
  pause: '<svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor"><rect x="6" y="5" width="4" height="14" rx="1"/><rect x="14" y="5" width="4" height="14" rx="1"/></svg>',
  play: '<svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor"><path d="M7 5v14l12-7z"/></svg>',
  x: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M6 6l12 12M18 6 6 18"/></svg>',
  finger: '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"><path d="M12 11v3a8 8 0 0 1-1.5 4.7M8 9.5a4 4 0 0 1 8 0v3.5a12 12 0 0 1-.8 4.3M5 13V9.5a7 7 0 0 1 12-4.9M19 9.5V12"/></svg>',
});

/* ---------- state defaults (merged into S) ---------- */
const DAY = 864e5, now0 = Date.now();
const SAMPLE_FILES = [
  ["Semester 5 notes.pdf", 48e6, 2], ["Resume_2026.docx", 2.1e6, 9], ["Aadhaar scan.pdf", 1.4e6, 40], ["Project report.pdf", 22e6, 5], ["Tax 2025-26.xlsx", 0.9e6, 60],
  ["Goa trip (412 photos).zip", 3.1e9, 30], ["Family Diwali 2026.jpg", 1.2e9, 34], ["Screenshots.zip", 0.4e9, 3],
  ["Convocation.mp4", 2.4e9, 80], ["Hackathon demo.mkv", 0.9e9, 1], ["Voice notes.m4a", 0.32e9, 12], ["Podcast drafts.mp3", 0.18e9, 20],
  ["Old laptop backup.zip", 4.6e9, 240], ["Code projects.7z", 0.8e9, 15], ["Misc.bin", 0.21e9, 50],
];
function fmt(b) { if (b >= 1e12) return (b / 1e12).toFixed(1) + " TB"; if (b >= 1e9) return (b / 1e9).toFixed(b >= 10e9 ? 0 : 1) + " GB"; if (b >= 1e6) return (b / 1e6).toFixed(b >= 10e6 ? 0 : 1) + " MB"; return Math.max(1, Math.round(b / 1e3)) + " KB"; }
const uid = () => Math.random().toString(36).slice(2, 10);
function defaults() {
  // a new account starts empty: no sample files, devices or notifications pretending to be real
  if (!S.files) S.files = [];
  S.cfg = Object.assign({ lockOn: false, pinHash: "", lockAfter: 60, backupOn: false, folders: ["Camera"], wifiOnly: true, charging: false, lastBackup: 0, osNotif: false }, S.cfg || {});
  delete S.cfg.plan; delete S.invoices; // left over from the billing prototype
  if (!S.devices) S.devices = [{ id: "this", name: thisDeviceName(), kind: /Android|iPhone/i.test(navigator.userAgent) ? "phone" : "laptop", seen: "Active now", me: true }];
  if (!S.notifs) S.notifs = [];
  S.emailPrefs = Object.assign(defaultEmailPrefs(), { news: !!S.data.news }, S.emailPrefs || {});
  S.ui = Object.assign({ q: "", sort: "date", filter: "all" }, S.ui || {});
}
function thisDeviceName() {
  const ua = navigator.userAgent;
  return /Android/i.test(ua) ? "This phone · Android" : /Windows/i.test(ua) ? "This PC · Windows" : "This device";
}

/* ---------- files ---------- */
const CAT = {
  docs: { k: "Documents", c: "--c-docs", icon: () => I.doc, ext: /\.(pdf|docx?|xlsx?|pptx?|txt|md|csv|odt)$/i },
  photos: { k: "Photos", c: "--c-photos", icon: () => I.photo, ext: /\.(jpe?g|png|gif|webp|heic)$/i },
  videos: { k: "Videos", c: "--c-videos", icon: () => I.video, ext: /\.(mp4|mkv|mov|avi|webm)$/i },
  audio: { k: "Audio", c: "--c-audio", icon: () => I.audio, ext: /\.(mp3|m4a|wav|flac|ogg|aac)$/i },
  archives: { k: "Archives", c: "--c-archives", icon: () => I.zip, ext: /\.(zip|7z|rar|gz|tar)$/i },
  other: { k: "Other", c: "--c-other", icon: () => I.other, ext: /$^/ },
};
function catOf(name) {
  if (/photos|screenshots/i.test(name)) return "photos";
  for (const [id, c] of Object.entries(CAT)) if (c.ext.test(name)) return id;
  return "other";
}
const live = () => S.files.filter((f) => !f.trashed);
const trashed = () => S.files.filter((f) => f.trashed);
const used = () => live().reduce((a, f) => a + f.size, 0);
const catSize = (id) => live().filter((f) => f.cat === id).reduce((a, f) => a + f.size, 0);
const catCount = (id) => live().filter((f) => f.cat === id).length;
function ago(t) {
  const s = (Date.now() - t) / 1000;
  if (s < 60) return "just now"; if (s < 3600) return Math.floor(s / 60) + " min ago";
  if (s < 86400) return Math.floor(s / 3600) + " h ago"; if (s < 2 * 86400) return "yesterday";
  return new Date(t).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: new Date(t).getFullYear() === new Date().getFullYear() ? undefined : "numeric" });
}

/* ---------- space: no plans or billing for now ----------
   What fits is what the hosts on the network have free. Each file is kept as copiesN() locked copies, so the room
   for new files is about a third of the hosts' free space. Unknown (null) until the host list has loaded. */
function netHosts() { return Object.values(NET.providers || {}).filter((p) => p.state !== "exited" && p.state !== "suspended"); }
function netFree() { const h = netHosts(); return h.length ? h.reduce((a, p) => a + Math.max(0, (p.capacity_bytes || 0) - (p.used_bytes || 0)), 0) : null; }
function netRoom() { const f = netFree(); return f === null ? null : Math.floor(f / copiesN()); }
const DEMO_ROOM = 200e9; // the phone demo pretends to have this much
function roomLeft() { return DEMO_ON ? Math.max(0, DEMO_ROOM - used()) : netRoom(); }
function spaceLine() { const r = roomLeft(); return r === null ? "free for now" : `room for about ${fmt(r)} more`; }

/* ---------- glassy notifications ---------- */
function notify(t, b, k = "acc", { os = true } = {}) {
  S.notifs.unshift({ id: uid(), t, b, at: Date.now(), read: false, k });
  S.notifs = S.notifs.slice(0, 40); save();
  glass(t, b, k);
  updateBells();
  if (os && S.cfg.osNotif) osNotify(t, b);
}
function glass(t, b, k) {
  let stack = document.getElementById("glass-stack");
  if (!stack) { stack = document.createElement("div"); stack.id = "glass-stack"; document.body.appendChild(stack); }
  const el = document.createElement("div");
  el.className = "glass-pop"; el.setAttribute("role", "status");
  const sym = { ok: "✓", acc: "↻", warn: "!", info: "i" }[k] || "•";
  el.innerHTML = `<span class="g-ico ${k}">${sym}</span><div class="g-body"><b>${esc(t)}</b><span>${esc(b)}</span></div><button class="g-x" aria-label="Dismiss">${I.x}</button>`;
  const close = () => { el.classList.add("out"); setTimeout(() => el.remove(), 320); };
  el.querySelector(".g-x").onclick = close;
  el.onclick = (e) => { if (!e.target.closest(".g-x")) { close(); openNotifs(); } };
  stack.prepend(el);
  setTimeout(close, 4800);
}
async function osNotify(title, body) {
  const n = window.__TAURI__ && window.__TAURI__.notification;
  try {
    if (n) {
      let ok = await n.isPermissionGranted();
      if (!ok) ok = (await n.requestPermission()) === "granted";
      if (ok) n.sendNotification({ title, body });
    } else if ("Notification" in window && Notification.permission === "granted" && document.hidden) {
      new Notification(title, { body });
    }
  } catch { /* system notifications are optional */ }
}
const unread = () => S.notifs.filter((n) => !n.read).length;
function updateBells() {
  document.querySelectorAll("[data-bell]").forEach((b) => {
    const n = unread(); let dot = b.querySelector(".badge");
    if (n && !dot) { dot = document.createElement("span"); dot.className = "badge"; b.appendChild(dot); }
    if (dot) { if (n) dot.textContent = n > 9 ? "9+" : n; else dot.remove(); }
  });
}

/* ---------- app lock ---------- */
let locked = false, hiddenAt = 0;
async function hashPin(pin) {
  const data = new TextEncoder().encode("bz-pin:" + pin);
  if (crypto.subtle) { const h = await crypto.subtle.digest("SHA-256", data); return [...new Uint8Array(h)].map((x) => x.toString(16).padStart(2, "0")).join(""); }
  let h = 0; for (const c of data) h = (h * 31 + c) | 0; return String(h);
}
document.addEventListener("visibilitychange", () => {
  if (!(S.stage === "done" && S.kind !== "company" && S.cfg && S.cfg.lockOn)) return;
  if (document.hidden) hiddenAt = Date.now();
  else if (hiddenAt && Date.now() - hiddenAt >= S.cfg.lockAfter * 1000) { locked = true; window.__lockBioAsked = false; render(); }
});

function lockScreen() {
  return `<div class="onb lock"><div class="onb-card enter" style="max-width:360px;text-align:center">
    <div class="lock-ic">${I.lock}</div>
    <h1 id="main" tabindex="-1" style="font-size:26px">Clear Sky is locked</h1>
    <p class="lede" style="margin-bottom:18px">Enter your 4-digit PIN</p>
    <div class="pin-dots" id="dots">${"<i></i>".repeat(4)}</div>
    <div class="pin-pad">${[1, 2, 3, 4, 5, 6, 7, 8, 9, "fp", 0, "del"].map((k) =>
      k === "fp" ? (bioAvailable() ? `<button data-k="fp" aria-label="Use fingerprint">${I.finger}</button>` : `<span></span>`)
        : k === "del" ? `<button data-k="del" aria-label="Delete">⌫</button>` : `<button data-k="${k}">${k}</button>`).join("")}</div>
    <p class="muted" id="lockmsg" style="font-size:13px;min-height:20px"></p>
    <button class="linkbtn" id="forgotPin" style="margin-top:4px">Forgot PIN?</button>
  </div></div>`;
}
function forgotPinScreen() {
  return `<div class="onb lock"><div class="onb-card enter" style="max-width:400px">
    <button class="back" id="pinBack">${I.back} Back</button>
    <h1 style="font-size:26px">Reset your PIN</h1>
    <p class="lede" style="margin-bottom:16px">Enter the 6-digit code to turn app lock off, then set a new PIN in Profile.</p>
    <form id="pf" novalidate style="display:grid;gap:14px">
      <div class="otp">${Array.from({ length: 6 }, (_, i) => `<input inputmode="numeric" maxlength="1" aria-label="Digit ${i + 1}">`).join("")}</div>
      <div class="note"><span>🧪</span><span><b>Demo:</b> no mail server yet. Your code is <b>${S.pinResetCode}</b>.</span></div>
      <div class="field err" id="pferr" hidden></div>
      <button class="btn" type="submit">Turn off app lock</button>
    </form>
  </div></div>`;
}
function bindForgot() {
  document.getElementById("pinBack").onclick = () => { S.pinReset = false; render(); };
  const boxes = [...document.querySelectorAll(".otp input")], err = document.getElementById("pferr");
  boxes[0].focus();
  boxes.forEach((b, i) => {
    b.oninput = () => { b.value = b.value.replace(/\D/g, ""); if (b.value && boxes[i + 1]) boxes[i + 1].focus(); };
    b.onkeydown = (e) => { if (e.key === "Backspace" && !b.value && boxes[i - 1]) boxes[i - 1].focus(); };
  });
  document.getElementById("pf").onsubmit = (e) => {
    e.preventDefault();
    if (boxes.map((b) => b.value).join("") !== S.pinResetCode) { err.textContent = "That code doesn't match."; err.hidden = false; boxes.forEach((b) => b.value = ""); boxes[0].focus(); return; }
    S.cfg.lockOn = false; S.cfg.pinHash = ""; S.pinReset = false; delete S.pinResetCode; save();
    locked = false; S.page = "profile"; render();
    notify("App lock turned off", "Set a new PIN any time in Profile → Security.", "info", { os: false });
  };
}
function bindLock() {
  let pin = "";
  const dots = [...document.querySelectorAll("#dots i")], msg = document.getElementById("lockmsg");
  const paint = () => dots.forEach((d, i) => d.classList.toggle("on", i < pin.length));
  const press = async (k) => {
    if (k === "fp") {
      try { await bioVerify(); locked = false; render(); }
      catch (x) { if (!/cancel|negative|user/i.test(x.message)) msg.textContent = "Fingerprint didn't work. Use your PIN."; }
      return;
    }
    if (k === "del") pin = pin.slice(0, -1); else if (pin.length < 4) pin += k;
    paint();
    if (pin.length === 4) {
      if ((await hashPin(pin)) === S.cfg.pinHash) { locked = false; render(); }
      else { document.getElementById("dots").classList.add("shake"); msg.textContent = "Wrong PIN"; setTimeout(() => { pin = ""; paint(); document.getElementById("dots").classList.remove("shake"); }, 450); }
    }
  };
  document.querySelectorAll(".pin-pad button").forEach((b) => b.onclick = () => press(b.dataset.k));
  if (bioAvailable() && !window.__lockBioAsked) { window.__lockBioAsked = true; setTimeout(() => press("fp"), 350); } // ask once each time the lock appears
  document.getElementById("forgotPin").onclick = () => { S.pinReset = true; S.pinResetCode = String(Math.floor(100000 + Math.random() * 900000)); render(); };
  document.onkeydown = (e) => { if (!locked) return; if (/^\d$/.test(e.key)) press(e.key); if (e.key === "Backspace") press("del"); };
}

/* ---------- shell ---------- */
const IS_PHONE = document.documentElement.classList.contains("phone");
let notifOpen = false, setNotifFn = null;
let profOpen = false; // phone: the profile is a panel that opens from the avatar, not a page
const PAGES = [
  { id: "profile", label: "Profile", icon: I.person },
  { id: "storage", label: "Storage", icon: I.disk },
  ...(TAURI_CORE ? [{ id: "local", label: "Local", icon: I.laptop }] : []), // desktop app: downloads saved on this laptop
  { id: "protection", label: "Protection", icon: I.shield },
];
const TAB_PAGES = IS_PHONE ? [{ id: "home", label: "Home", icon: I.home }, { id: "storage", label: "Storage", icon: I.disk }] : PAGES;
if (IS_PHONE && S.page !== "home") S.page = "home"; // the phone app always opens on Home
let pushAnim = false, slSlide = 0; // phone: Storage slides in from the right; slSlide = Categories / Files / Auto-backup
/* The session is saved. The encryption key is in memory only, unless "Stay signed in" (desktop app) sealed it with
   Windows DPAPI (remember.rs); otherwise reopening the app needs the password. */
function unlockScreen() {
  const bio = bioOn();
  return `<div class="onb lock"><div class="onb-card enter" style="max-width:400px">
    <div class="lock-ic">${bio ? I.finger : I.key}</div>
    <h1 id="main" tabindex="-1" style="font-size:26px;text-align:center">Welcome back</h1>
    <p class="lede" style="text-align:center;margin-bottom:16px">${bio ? "Touch the fingerprint sensor to unlock your files." : "Enter your password to unlock your files on this device."}</p>
    ${bio ? `<div style="display:grid;gap:14px"><button class="btn" type="button" id="ubio">${I.finger} Unlock with fingerprint</button>
      <div class="field err" id="uerr2" hidden></div>
      <button type="button" class="linkbtn" id="upwShow" style="justify-self:center">Use password instead</button></div>` : ""}
    <form id="uf" novalidate style="display:grid;gap:14px" ${bio ? "hidden" : ""}>
      <div class="field"><label for="upw">Password for ${esc(S.data.email)}</label><input id="upw" type="password" autocomplete="current-password"></div>
      <div class="field err" id="uerr" hidden></div>
      <button class="btn" type="submit" id="ugo">Unlock</button>
    </form>
    <p class="muted" style="margin:14px 0 0;font-size:13px;text-align:center">Not you? <button type="button" class="linkbtn" id="uout">Sign out</button></p>
  </div></div>`;
}
function bindUnlock() {
  const f = document.getElementById("uf"), err = document.getElementById("uerr"), btn = document.getElementById("ugo"), pw = document.getElementById("upw");
  const bio = document.getElementById("ubio"), bioErr = document.getElementById("uerr2");
  const showPw = () => { f.hidden = false; if (bio) { bio.parentElement.hidden = true; document.querySelector(".lede").textContent = "Enter your password to unlock your files on this device."; } pw.focus(); };
  const tryBio = async () => {
    try { if (await bioRestore()) { save(); render(); } else { showPw(); fieldError(err, "Fingerprint unlock expired. Enter your password.", "upw"); } }
    catch (x) { if (!/cancel|negative|user/i.test(x.message)) fieldError(bioErr, "Fingerprint didn't work. Try again or use your password.", "ubio"); }
  };
  if (bio) {
    bio.onclick = tryBio; document.getElementById("upwShow").onclick = showPw;
    if (!window.__bioAsked) { window.__bioAsked = true; setTimeout(tryBio, 350); }
  } else pw.focus();
  document.getElementById("uout").onclick = () => { locked = false; signOut(); };
  f.onsubmit = async (e) => {
    e.preventDefault();
    if (!pw.value) return fieldError(err, "Enter your password.", "upw");
    btn.disabled = true; btn.textContent = "Unlocking…";
    try { await accountUnlock(pw.value); save(); render(); }
    catch (x) { btn.disabled = false; btn.textContent = "Unlock"; pw.value = ""; fieldError(err, x.message, "upw"); }
  };
}

/* After the keys are in memory: load providers, catch up on changes, sync files, listen for live events. */

async function netAfterUnlock() {
  if (NET.started || !NET.encKey) return;
  NET.started = true;
  try {
    await refreshProviders();
    await catchUp();
    await syncFiles();
  } catch (e) {
    notify("Working offline", netErrText(e) + " Files you've stored can still be downloaded straight from their hosts.", "warn", { os: false });
  }
  try { const was = emailState(); await emailStatus(); if (emailState() !== was) refresh(false); }
  catch { /* offline, or an older network without /api/users/me */ }
  netStartEvents(liveRefresh);
  liveRefresh();
  offerFingerprint();
}
/* Phone: right after a password sign-in, offer to replace the password with the fingerprint (once). */
async function offerFingerprint() {
  if (!bioAvailable() || bioOn() || !NET.kit || !S.cfg || S.cfg.bioAsked) return;
  S.cfg.bioAsked = true; save();
  try { await bioEnable(); toast("Fingerprint unlock is on. No more password."); refresh(false); } catch { toast("You can turn on fingerprint unlock in your profile."); }
}
/* Re-draw after a live change, without stealing focus from a field the user is typing in. */
/* Only redraw when something the screen shows has really changed, and never under a finger or an open panel
   (live events can arrive every few seconds; redrawing on each one made the phone flash and cancel drags). */
let liveSig = "", liveWait = 0;
const viewSig = () => JSON.stringify([S.page, S.files.map((f) => [f.id, f.name, f.size, f.trashed, f.status, f.copies, f.onlineCopies, f.net]), S.notifs.length, S.notifs.filter((n) => !n.read).length, NET.online, Object.values(NET.providers || {}).filter((p) => p.online_now).length, S.cfg && S.cfg.backupOn]);
function liveRefresh(force) {
  if (!(S.stage === "done" && S.kind !== "company") || locked || !NET.encKey) return;
  const a = document.activeElement;
  if (document.querySelector(".scrim") || (a && /INPUT|SELECT|TEXTAREA/.test(a.tagName))) {
    const fl = document.getElementById("filelist"); if (fl) { fl.innerHTML = fileRows(); bindFileRows(); }
    return;
  }
  const sig = viewSig(); if (force !== true && sig === liveSig) return; // nothing visible changed
  if (IS_PHONE && (window.__touching || profOpen || notifOpen || pushAnim)) { clearTimeout(liveWait); liveWait = setTimeout(liveRefresh, 900); return; }
  liveSig = sig;
  refresh(false);
}

function userApp() {
  if (!S.net || !S.net.token) { // an account from the offline prototype: it has no keys on the network, so start again
    for (const k of Object.keys(S)) delete S[k];
    Object.assign(S, { stage: "welcome", kind: null, data: {}, page: "profile" }); save();
    return welcome();
  }
  defaults();
  if (!NET.encKey) return unlockScreen();
  if (locked) return S.pinReset ? forgotPinScreen() : lockScreen();
  const d = S.data, p = IS_PHONE && S.page === "profile" ? "storage" : S.page;
  const body = IS_PHONE ? pageHome() : ({ profile: pageProfile, storage: pageStorage, protection: pageProtection, local: TAURI_CORE ? pageLocal : null }[p] || pageProfile)();
  return `<div class="shell">
    <aside class="sidebar">
      <div class="brand"><div class="logo"><img src="logo.png" alt=""></div><div><b>Clear Sky</b></div></div>
      <div class="side-h">Library</div>
      ${PAGES.map((x) => `<button class="nav ${p === x.id ? "on" : ""}" data-page="${x.id}">${x.icon}<span>${x.label}</span></button>`).join("")}
      <div class="side-h">More</div>
      <button class="nav" data-open="notifs" data-bell>${I.bell}<span>Notifications</span></button>
      <button class="nav" data-open="upload">${I.plus}<span>Upload files</span></button>
      <button class="nav" data-open="trash">${I.trash}<span>Trash</span></button>
      <div class="side-foot"><div class="avatar">${esc(initials(d.name))}</div><div style="min-width:0"><b>${esc(d.name)}</b><small>${fmt(used())} stored</small></div></div>
    </aside>
    <main class="main">
      <div class="m-top">
        <button class="round" data-open="notifs" data-bell aria-label="Notifications">${I.bell}</button>
        <button class="round avatar-btn" id="avatarBtn" aria-label="Profile" aria-expanded="${profOpen}">${esc(initials(d.name).slice(0, 1))}</button>
      </div>
      <div class="page" id="main" tabindex="-1">${body}</div>
    </main>
    <nav class="pillbar ${p === "storage" && !pushAnim ? "st-open" : ""}" id="pillbar" aria-label="Pages">
      <div class="bar-swap"><div class="pills"><span class="pill-ind" aria-hidden="true"></span>${(() => { const t = TAB_PAGES.map((x) => `<button class="pill-tab ${p === x.id ? "on" : ""}" data-page="${x.id}" aria-label="${x.label}" aria-current="${p === x.id ? "page" : "false"}">${x.icon}</button>`); if (IS_PHONE) t.splice(0, 0, `<button class="pill-add" data-open="upload" aria-label="Upload files">${I.plus}</button>`); return t.join(""); })()}</div>
      ${IS_PHONE ? `<div class="sl-pills" role="tablist" aria-label="Storage sections"><span class="sl-ind" aria-hidden="true"></span>${SL.map(([l], i) => `<button role="tab" class="sl-tab ${i === slSlide ? "on" : ""}" data-sl="${i}" aria-selected="${i === slSlide}">${l}</button>`).join("")}</div>` : ""}
      </div>
    </nav>
    <input type="file" id="picker" multiple hidden>
    ${IS_PHONE ? `<section class="stack-page ${p === "storage" && !pushAnim ? "open" : ""}" id="stackStorage" aria-label="Storage" ${p === "storage" ? "" : "inert"}>${p === "storage" ? pageStoragePhone() : ""}</section>
    <div class="prof-scrim ${profOpen ? "open" : ""}" id="profScrim"></div>
    <section class="prof-panel ${profOpen ? "open" : ""}" id="profPanel" aria-label="Profile" ${profOpen ? "" : "inert"}>
      <div class="prof-top"><span class="grabber"></span><button class="x" id="profClose" aria-label="Close profile">✕</button></div>
      <div class="prof-body">${pageProfile()}</div>
    </section>
    <div class="prof-scrim ${notifOpen ? "open" : ""}" id="notifScrim"></div>
    <section class="prof-panel notif-panel ${notifOpen ? "open" : ""}" id="notifPanel" aria-label="Notifications" ${notifOpen ? "" : "inert"}>
      <div class="prof-top"><b class="np-title">Notifications</b><button class="x" id="notifClose" aria-label="Close notifications">✕</button></div>
      <div class="prof-body"><div class="list" id="nl">${notifListHtml()}</div>
        <div style="display:flex;gap:10px;margin-top:14px"><button class="btn ghost sm" id="nclear">Clear all</button></div></div>
    </section>` : ""}
  </div>`;
}

/* ---------- Profile ---------- */
function pageProfile() {
  const d = S.data, c = S.cfg;
  return `<div class="stagger">
    <div class="page-h"><div><h1>Profile</h1><p>Your account, security and preferences</p></div></div>
    <div class="card" style="display:flex;align-items:center;gap:16px">
      <div class="avatar" style="width:64px;height:64px;font-size:24px">${esc(initials(d.name))}</div>
      <div style="min-width:0;flex:1"><b style="font:600 20px var(--font-display)">${esc(d.name)}</b><div class="muted">${esc(d.email)}</div>
      <div style="margin-top:6px;display:flex;gap:6px;flex-wrap:wrap">${emailPill()}<span class="pill acc">Free for now</span></div></div>
    </div>
    <div>
      <div class="list-h">Personal information</div>
      <div class="list">
        <div class="li"><span class="k">Name</span><input data-f="name" value="${esc(d.name)}" aria-label="Name" autocomplete="given-name"></div>
        <div class="li click" data-open="email" role="button" tabindex="0"><span class="k">Email</span><span class="v">${esc(d.email)}</span><span class="end">${emailEnd()} ${I.chev}</span></div>
        <div class="li"><span class="k">Age</span><span class="v">${d.age === "minor" ? "Under 18" : "18 or older"}</span></div>
        ${d.parentConsent ? `<div class="li"><span class="k">Parental consent</span><span class="v">Given by ${esc(d.parentConsent.email)} on ${new Date(d.parentConsent.at).toLocaleDateString("en-IN")}</span></div>` : ""}
      </div>
      <p class="muted" style="font-size:12.5px;margin:8px 4px 0">That's everything we hold about you. We don't ask for your phone number, address or date of birth.</p>
    </div>
    <div>
      <div class="list-h">Account</div>
      <div class="list">
        ${row("devices", I.laptop, "Signed-in devices", `${S.devices.length}`)}
        ${row("network", I.globe, "Network", netServer())}
      </div>
    </div>
    <div>
      <div class="list-h">Security</div>
      <div class="list">
        <div class="li"><span class="k">Encryption</span><span class="v">AES-256, on your device</span><span class="end"><span class="pill ok">✓ On</span></span></div>
        <div class="li"><span class="row-ic">${I.lock}</span><div style="flex:1"><b style="font-weight:500">App lock</b><div class="muted" style="font-size:13px">${c.lockOn ? "PIN required to open" : "Ask for a PIN when the app opens"}</div></div>
          <label class="sw"><input type="checkbox" id="lockToggle" ${c.lockOn ? "checked" : ""} aria-label="App lock"><span></span></label></div>
        ${c.lockOn ? `<div class="li"><span class="k">Auto-lock</span><select id="lockAfter" class="inline-sel" aria-label="Auto-lock after">${[[0, "Immediately"], [60, "After 1 minute"], [300, "After 5 minutes"], [900, "After 15 minutes"]].map(([v, l]) => `<option value="${v}" ${c.lockAfter == v ? "selected" : ""}>${l}</option>`).join("")}</select></div>
        <div class="li click" data-open="lockNow" role="button" tabindex="0"><span class="row-ic">${I.lock}</span><span class="v">Lock now</span><span class="end">${I.chev}</span></div>` : ""}
        ${TAURI_CORE ? `<div class="li"><span class="row-ic">${I.laptop}</span><div style="flex:1"><b style="font-weight:500">Stay signed in on this laptop</b><div class="muted" style="font-size:13px">${c.stay !== false ? "Opens straight to your files. Your keys are sealed by Windows for your user on this PC." : "Asks for your password each time the app opens"}</div></div>
          <label class="sw"><input type="checkbox" id="stayToggle" ${c.stay !== false ? "checked" : ""} aria-label="Stay signed in on this laptop"><span></span></label></div>` : ""}
        ${bioAvailable() ? `<div class="li"><span class="row-ic">${I.key}</span><div style="flex:1"><b style="font-weight:500">Unlock with fingerprint</b><div class="muted" style="font-size:13px">${bioOn() ? "Your keys are sealed in this phone's secure chip. A fingerprint opens them." : "Skip the password when you open Clear Sky."}</div></div>
          <label class="sw"><input type="checkbox" id="bioToggle" ${bioOn() ? "checked" : ""} aria-label="Unlock with fingerprint"><span></span></label></div>` : ""}
        ${row("recovery", I.key, "Recovery kit", c.recoverySaved ? "✓ Saved" : "Not saved yet")}
      </div>
    </div>
    <div>
      <div class="list-h">Appearance</div>
      ${themePicker()}
    </div>
    <div>
      <div class="list-h">Notifications</div>
      <div class="list">
        ${[["n1", "Repair alerts", "When a copy is lost and rebuilt", true], ["n3", "Coverage warnings", "When your files aren't covered 24 hours", true]].map(([id, t, s, on]) => `
        <div class="li"><div style="flex:1"><b style="font-weight:500">${t}</b><div class="muted" style="font-size:13px">${s}</div></div>
        <label class="sw"><input type="checkbox" ${(d[id] ?? on) ? "checked" : ""} data-t="${id}" aria-label="${t}"><span></span></label></div>`).join("")}
        <div class="li"><div style="flex:1"><b style="font-weight:500">System notifications</b><div class="muted" style="font-size:13px">Also show alerts outside the app</div></div>
        <label class="sw"><input type="checkbox" id="osNotif" ${c.osNotif ? "checked" : ""} aria-label="System notifications"><span></span></label></div>
        <div class="li click" data-open="testNotif" role="button" tabindex="0"><span class="row-ic">${I.bell}</span><span class="v">Send a test notification</span><span class="end">${I.chev}</span></div>
      </div>
    </div>
    <div>
      <div class="list-h">Privacy & data</div>
      <div class="list">
        ${row("exportData", I.down, "Download my data", "JSON")}
        ${row("emailPrefs", I.mail, "Email preferences", S.emailPrefs.news || S.emailPrefs.summary ? "Some optional on" : "Essential only")}
        ${row("cookieSettings", I.lock, "Cookies and storage", prefsAllowed() ? "Preferences on" : "Essential only")}
        ${row("dataRequest", I.help, "Data request", "Access, correction, deletion")}
        ${row("legal:privacy", I.doc, "Privacy policy", "")}
        ${row("legal:terms", I.doc, "Terms of service", "")}
        ${row("legal:cookies", I.doc, "Cookie policy", "")}
      </div>
    </div>
    <div>
      <div class="list-h">Support</div>
      <div class="list">${row("help", I.help, "Help & about", "v0.2.1")}${row("legal:business", I.building, "Business details", "")}</div>
    </div>
    ${DEMO_ON ? `<div>
      <div class="list-h">🧪 Demo tools</div>
      <div class="list">${row("demoFiles", I.doc, "Add sample files", "pretend files, nothing uploaded")}</div>
    </div>` : ""}
    <div>
      <div class="list-h">Danger zone</div>
      <div class="list">
        <div class="li click" id="signout" role="button" tabindex="0"><span class="v">Sign out</span><span class="end">${I.chev}</span></div>
        <div class="li click danger" data-open="deleteAcct" role="button" tabindex="0"><span class="row-ic">${I.trash}</span><span class="v">Delete account</span><span class="end">${I.chev}</span></div>
      </div>
    </div>
    <p class="muted" style="font-size:12.5px;margin-top:14px">Forgot your password? It can't be reset, because only your password can unlock your files. Save your recovery kit.</p>
  </div>`;
}
function row(open, icon, label, end) {
  return `<div class="li click" data-open="${open}" role="button" tabindex="0"><span class="row-ic">${icon}</span><span class="v">${label}</span><span class="end">${esc(end)} ${I.chev}</span></div>`;
}

/* ---------- email status (CONTRACT-CHANGES #7): only the network's answer (S.net.email) counts ---------- */
function emailState() {
  if (DEMO_ON || S.demo) return "demo";
  const e = S.net && S.net.email;
  if (!e) return "unknown";
  if (e.verified) return "verified";
  if (!e.service && !e.required) return "off";          // this network doesn't check emails
  return e.required ? "required" : "unverified";          // required = made after checks were on: uploads paused
}
function emailPill() {
  return { demo: '<span class="pill">🧪 Demo account</span>', verified: '<span class="pill ok">✓ Email verified</span>',
    required: '<span class="pill warn">Email not verified · uploads paused</span>', unverified: '<span class="pill warn">Email not verified</span>' }[emailState()] || "";
}
function emailEnd() {
  return { demo: "Demo · not checked", verified: "✓ Verified", required: "Not verified", unverified: "Not verified",
    off: "Not checked on this network", unknown: NET.online === false ? "Unknown while offline" : "Not checked yet" }[emailState()];
}
function emailNote() {
  const st = emailState();
  if (st === "required") return `<div class="note"><span>!</span><span><b>Verify your email to upload.</b> This network checks emails for new accounts. Files you already have are fine. <button class="linkbtn" data-open="email">Verify now</button></span></div>`;
  if (st === "unverified") return `<div class="note"><span>✉</span><span>Your email isn't verified yet. Uploads still work. <button class="linkbtn" data-open="email">Verify</button></span></div>`;
  return "";
}
function openEmail() {
  const st = emailState(), e = (S.net && S.net.email) || {};
  if (st === "demo") return sheet("Email", `<div class="note"><span>🧪</span><span><b>Demo account.</b> It lives only on this phone, so its email isn't checked and no email is ever sent.</span></div>`);
  if (st === "verified") return sheet("Email", `<div class="list"><div class="li"><span class="k">Address</span><span class="v">${esc(e.hint || S.data.email)}</span><span class="end"><span class="pill ok">✓ Verified</span></span></div></div>
    <p class="muted" style="font-size:13px;margin:10px 2px 0">This only proves the address is yours. It can't reset your password or open your files: only your password or recovery kit can.</p>`);
  if (st === "off") return sheet("Email", `<div class="note"><span>i</span><span>This network doesn't check email addresses: its owner hasn't turned email checks on. Nothing to do here, and uploads work as normal.</span></div>`);
  sheet("Verify your email", `
    <p class="muted" style="margin:0 0 12px">${st === "required" ? "This network checks emails for accounts made after it turned checks on, so your uploads are paused until you verify." : "Verifying proves this address is yours. It doesn't change your password or your keys."}</p>
    <div class="list"><div class="li"><span class="k">Address</span><span class="v">${esc(S.data.email)}</span></div></div>
    ${e.service === false ? `<div class="note" style="margin-top:12px"><span>!</span><span>This network can't send emails right now: its mail server isn't set up. Ask the network's owner.</span></div>` : ""}
    <button class="btn sm" id="esend" style="margin-top:12px">Email me a code</button>
    <form id="ef" novalidate style="margin-top:16px">
      <div class="field"><label for="ecode">Code from the email</label><input id="ecode" autocomplete="one-time-code" autocapitalize="characters" spellcheck="false" maxlength="16" placeholder="ABCDE-FGHJK" style="font-family:ui-monospace,Consolas,monospace;font-size:18px;letter-spacing:.14em;text-transform:uppercase"></div>
      <div class="field err" id="eerr" hidden></div>
      <button class="btn" type="submit">Verify email</button>
    </form>`, (b, close) => {
    const err = b.querySelector("#eerr"), send = b.querySelector("#esend"), label = send.textContent;
    send.onclick = async () => {
      send.disabled = true;
      try { const r = await emailStart(S.data.email); err.hidden = true; toast("Code sent. It works once, for 30 minutes."); cooldownBtn(send, r.resend_after_s || 60, label); b.querySelector("#ecode").focus(); }
      catch (x) { send.disabled = false; if (x.retry_after_s) cooldownBtn(send, x.retry_after_s, label); fieldError(err, emailErrText(x)); }
    };
    b.querySelector("#ef").onsubmit = async (ev) => {
      ev.preventDefault();
      const v = b.querySelector("#ecode").value, btn = b.querySelector('#ef button[type="submit"]');
      if (!v.trim()) return fieldError(err, "Enter the code from the email.", "ecode");
      btn.disabled = true;
      try { await emailVerify(v); close(); toast("Email verified"); refresh(false); }
      catch (x) { btn.disabled = false; fieldError(err, emailErrText(x), "ecode"); }
    };
  });
}

/* ---------- Storage ---------- */
function stParts() {
  const U = used(), R = roomLeft(), c = S.cfg, ui = S.ui;
  const P = U + (R || 0); // the bar: what you store against what would still fit
  return {
    usage: `    <div class="card">
      <div class="big-num">${fmt(U)} <small>stored · ${spaceLine()}</small></div>
      <div class="bar" role="img" aria-label="Storage by category">${Object.entries(CAT).map(([id, cat], i) => `<i style="width:${Math.min(100, (catSize(id) / Math.max(P, U, 1)) * 100)}%;background:var(${cat.c});animation-delay:${i * 0.06}s"></i>`).join("")}</div>
      <div class="legend">${Object.entries(CAT).map(([, cat]) => `<span><i class="dot" style="background:var(${cat.c})"></i>${cat.k}</span>`).join("")}${R === null ? "" : `<span><i class="dot" style="background:var(--line)"></i>Room on the network · ${fmt(R)}</span>`}</div>
      ${R !== null && !DEMO_ON && R < 1e9 ? `<div class="note" style="margin-top:14px"><span>!</span><span>The network is nearly full right now. Uploads still work while any host has room, and more room appears as hosts join.</span></div>` : ""}
    </div>`,
    trans: `<div id="transfers"></div>`,
    mail: emailNote(),
    cats: `    <div>
      <div class="list-h">Categories</div>
      <div class="list">${Object.entries(CAT).map(([id, cat]) => `
        <div class="li click cat" data-cat="${id}" tabindex="0" role="button">
          <span class="ic" style="background:var(${cat.c})">${cat.icon()}</span>
          <div><b>${cat.k}</b><small>${catCount(id)} item${catCount(id) === 1 ? "" : "s"}</small></div>
          <span class="end">${fmt(catSize(id))} ${I.chev}</span>
        </div>`).join("")}
      </div>
    </div>`,
    files: `    <div id="files-anchor">
      <div class="list-h">All files</div>
      <div class="toolbar">
        <label class="search">${I.search}<input id="q" type="search" placeholder="Search files" value="${esc(ui.q)}" aria-label="Search files"></label>
        <select id="sort" class="inline-sel boxed" aria-label="Sort">${[["date", "Newest"], ["size", "Largest"], ["name", "Name A–Z"]].map(([v, l]) => `<option value="${v}" ${ui.sort === v ? "selected" : ""}>${l}</option>`).join("")}</select>
      </div>
      <div class="chips" role="tablist" aria-label="Filter by type">${[["all", "All"], ...Object.entries(CAT).map(([id, c]) => [id, c.k])].map(([id, l]) => `<button class="chip ${ui.filter === id ? "on" : ""}" data-filter="${id}" role="tab" aria-selected="${ui.filter === id}">${l}</button>`).join("")}</div>
      <div class="list" id="filelist">${fileRows()}</div>
      <div class="list" style="margin-top:10px"><div class="li click" data-open="trash" role="button" tabindex="0"><span class="row-ic">${I.trash}</span><span class="v">Trash</span><span class="end">${trashed().length} item${trashed().length === 1 ? "" : "s"} ${I.chev}</span></div></div>
    </div>`,
    back: `    <div>
      <div class="list-h">Auto-backup</div>
      <div class="list">
        <div class="li" style="opacity:.6"><span class="row-ic">${I.backup}</span><div style="flex:1"><b style="font-weight:500">Back up automatically</b><div class="muted" style="font-size:13px">Not built yet: Clear Sky can't watch folders on this device. Use Back up now to choose files.</div></div>
          <label class="sw"><input type="checkbox" disabled aria-label="Back up automatically (not available yet)"><span></span></label></div>
        <div class="li click" id="backupNow" role="button" tabindex="0"><span class="v">Back up now (choose files)</span><span class="end">${I.chev}</span></div>
      </div>
    </div>`,
    grid: `    <div class="grid two" style="margin-top:22px">
      <div class="card"><h3>Copies</h3><p class="sub">Each file is kept as ${copiesN() === 1 ? "1 locked copy" : copiesN() + " locked copies"}</p><div class="big-num" style="font-size:30px">${copiesN()} × <small>${fmt(U)} on helpers' devices</small></div><p class="muted" style="font-size:13px;margin:10px 0 0">Helpers keep them on different devices, so one being off or lost doesn't matter.</p></div>
      ${helpersCard()}
    </div>`,
    pageh: `    <div class="page-h"><div><h1>Storage</h1><p>What you've stored and where the space goes</p></div><button class="btn sm desk" data-open="upload">${I.plus} Upload</button></div>`,
  };
}
function helpersCard() {
  if (DEMO_ON) return `<div class="card"><h3>Helpers</h3><p class="sub">Demo</p><div class="big-num" style="font-size:30px">6 <small>pretend helpers</small></div><p class="muted" style="font-size:13px;margin:10px 0 0">Nothing is uploaded in the demo.</p></div>`;
  const h = netHosts(), on = h.filter((p) => p.online_now).length, R = netRoom();
  return `<div class="card click" data-open="network" role="button" tabindex="0"><h3>Helpers</h3><p class="sub">Devices lending space, anywhere on the internet</p><div class="big-num" style="font-size:30px">${on} <small>of ${h.length} on right now</small></div><p class="muted" style="font-size:13px;margin:10px 0 0">${R === null ? "Loading…" : `Room for about ${fmt(R)} more · free for now`}</p></div>`;
}
function pageStorage() {
  const P = stParts();
  return `<div class="stagger">
${P.pageh}
${P.mail}
${P.usage}
${P.trans}
${P.cats}
${P.files}
${P.back}
${P.grid}
  </div>`;
}
/* phone: Storage is its own page that slides in from the right, with a swipe slider */
const SL = [["Categories", "cats"], ["Files", "files"], ["Backup", "back"]];
function pageStoragePhone() {
  const P = stParts();
  const body = { cats: P.mail + P.usage + P.trans + P.cats + P.grid, files: P.files, back: P.back };
  return `<div class="st-head"><button class="round" id="stBack" aria-label="Back to Home">${I.back}</button><div><h1>Storage</h1><p>What you've stored and where the space goes</p></div></div>
    <div class="sl-track" id="slTrack">${SL.map(([, k]) => `<section class="sl-slide" ${k === "files" ? 'id="files-anchor"' : ""}><div class="stagger">${body[k]}</div></section>`).join("")}</div>`;
}
function pageHome() {
  const d = S.data, U = used(), R = roomLeft(), P = U + (R || 0), files = live(), net = files.filter((f) => f.net);
  const recent = [...files].sort((a, b) => b.at - a.at).slice(0, 4);
  const hr = new Date().getHours(), hi = hr < 12 ? "Good morning" : hr < 18 ? "Good afternoon" : "Good evening";
  return `<div class="stagger">
    <div class="page-h"><div><h1>${hi}, ${esc((d.name || "").split(" ")[0])}</h1><p>Your files, locked and kept safe</p></div></div>
    ${emailNote()}
    <div class="card click" data-page="storage" role="button" tabindex="0">
      <div class="big-num">${fmt(U)} <small>stored · ${spaceLine()}</small></div>
      <div class="bar" role="img" aria-label="Storage used"><i style="width:${Math.min(100, (U / Math.max(P, 1)) * 100)}%;background:var(--spark)"></i></div>
      <p class="muted" style="font-size:13px;margin:10px 0 0">${files.length} file${files.length === 1 ? "" : "s"} · tap to open Storage</p>
    </div>
    <div class="card"><h3>Protection</h3>
      <p class="sub">${net.length ? `${net.length} file${net.length === 1 ? " is" : "s are"} locked and kept on ${copiesN() === 1 ? "a helper's device" : copiesN() + " helpers' devices each"}.` : `Upload a file and it is locked and kept on ${copiesN() === 1 ? "a helper's device" : copiesN() + " helpers' devices"}.`}</p>
      <div class="chips tight"><span class="pill ok">✓ Locked on this device</span><span class="pill acc">${copiesText()}</span></div>
    </div>
    <div>
      <div class="list-h">Recent</div>
      <div class="list">${recent.length ? recent.map((f) => { const c = CAT[f.cat] || CAT.other; return `<div class="li click cat" data-file="${f.id}" tabindex="0" role="button"><span class="ic" style="background:var(${c.c})">${c.icon()}</span><div style="min-width:0;flex:1"><b class="ell">${esc(f.name)}</b><small>${fmt(f.size)} · ${ago(f.at)}</small></div><span class="end">${I.chev}</span></div>`; }).join("") : `<div class="empty">Nothing here yet.</div>`}</div>
    </div>
    <div class="list"><div class="li click" data-open="upload" role="button" tabindex="0"><span class="row-ic">${I.plus}</span><span class="v">Upload files</span><span class="end">${I.chev}</span></div></div>
  </div>`;
}
function filtered() {
  const { q, sort, filter } = S.ui, ql = q.trim().toLowerCase();
  const list = live().filter((f) => (filter === "all" || f.cat === filter) && (!ql || f.name.toLowerCase().includes(ql)));
  list.sort(sort === "size" ? (a, b) => b.size - a.size : sort === "name" ? (a, b) => a.name.localeCompare(b.name) : (a, b) => b.at - a.at);
  return list;
}
function fileRows() {
  const list = filtered();
  if (!list.length) return `<div class="empty">${S.ui.q ? `No files match “${esc(S.ui.q)}”.` : "Nothing here yet."}</div>`;
  return list.map((f) => { const c = CAT[f.cat]; return `
    <div class="li click cat" data-file="${f.id}" tabindex="0" role="button">
      <span class="ic" style="background:var(${c.c})">${c.icon()}</span>
      <div style="min-width:0;flex:1"><b class="ell">${esc(f.name)}</b><small>${fmt(f.size)} · ${ago(f.at)}${f.shared ? " · 🔗 shared" : ""}${f.sample ? " · sample" : ""}</small></div>
      <span class="end">${I.chev}</span>
    </div>`; }).join("");
}

/* ---------- transfers (simulated: encrypt → upload / download) ---------- */
const transfers = [];
let ticker = null;
function startTransfer(t) {
  transfers.push(Object.assign({ id: uid(), p: 0, state: "run" }, t));
  drawTransfers();
  if (!ticker) ticker = setInterval(tick, 120);
}
function tick() {
  let active = 0;
  for (const t of transfers) {
    if (t.state !== "run" || t.real) continue;
    active++;
    const speed = 22e6 * 0.12; // ~22 MB/s, sample files only (the demo)
    t.p = Math.min(1, t.p + Math.max(0.012, speed / Math.max(t.size, 1)));
    if (t.p >= 1) { t.state = "done"; finish(t); }
  }
  drawTransfers();
  if (!active) { clearInterval(ticker); ticker = null; setTimeout(() => { for (let i = transfers.length - 1; i >= 0; i--) if (transfers[i].state !== "run" && transfers[i].state !== "paused") transfers.splice(i, 1); drawTransfers(); }, 2500); }
}
function finish(t) {
  if (t.dir === "up") {
    const id = t.fid || uid(); if (t.file) blobs.set(id, t.file);
    S.files.push({ id, name: t.name, size: t.size, at: Date.now(), cat: catOf(t.name), trashed: 0 });
    save();
    notify("Stored safely", `${t.name} is locked and kept as ${copiesText()}.`, "ok");
    if (S.page === "storage") { const fl = document.getElementById("filelist"); if (fl) fl.innerHTML = fileRows(); }
  } else {
    notify("Download ready", `${t.name} was checked and unlocked on this device.`, "ok");
    if (t.blob) saveBlob(t.blob, t.name);
  }
}
/* Real transfers: locked here with bzcrypto.js, sent to / fetched from the network (api.js). */
function realUpload(file) {
  const t = { id: uid(), dir: "up", name: file.name, size: Math.max(file.size, 1), p: 0, state: "run", real: true };
  transfers.push(t); drawTransfers();
  uploadReal(file, { onProgress: (p) => { t.p = p; drawSoon(); }, setAbort: (fn) => { t.abort = fn; } })
    .then(({ info, fid, size }) => {
      const f = { id: fid, name: file.name, size, at: Date.now(), cat: catOf(file.name), trashed: 0, net: true };
      applyInfo(f, info); S.files.push(f); save();
      endTransfer(t, "done");
      notify("Uploaded and locked", info.status === "stored" ? `${file.name} is kept as ${copiesText()}.` : `${file.name} is locked. ${copiesN() === 1 ? "Its copy is being placed on a helper now." : `Its ${copiesN()} copies are being placed on helpers now.`}`, "ok");
      liveRefresh();
    })
    .catch((e) => {
      endTransfer(t, e.name === "AbortError" ? "cancel" : "fail");
      if (e.name !== "AbortError") notify("Upload failed", `${file.name}: ${netErrText(e)}`, "warn", { os: false });
      if (e.code === "EMAIL_NOT_VERIFIED") emailStatus().then(() => refresh(false)).catch(() => {});
    });
}
function realDownload(f) {
  const ctrl = new AbortController();
  const t = { id: uid(), dir: "down", name: f.name, size: Math.max(f.size, 1), p: 0, state: "run", real: true, abort: () => ctrl.abort() };
  transfers.push(t); drawTransfers();
  downloadReal(f.id, { onProgress: (p) => { t.p = p; drawSoon(); }, signal: ctrl.signal })
    .then(async (out) => {
      if (TAURI_CORE) { // desktop: straight into this account's Local folder
        try {
          const saved = await localSave(out.blob, out.name || f.name);
          endTransfer(t, "done");
          notify("Saved to Local", `${saved} was checked, unlocked and saved on this laptop (served by ${out.via}).`, "ok");
          if (S.page === "local") localPaint();
        } catch (e) { endTransfer(t, "fail"); notify("Couldn't save", `${f.name}: ${e.message || e}`, "warn", { os: false }); }
        return;
      }
      if (window.ClearSkyFiles) { // phone app: straight into the phone's Downloads folder
        try {
          const where = await phoneSave(out.blob, out.name || f.name);
          endTransfer(t, "done");
          notify("Saved to " + where, `${f.name} was checked, unlocked and saved on this phone (served by ${out.via}).`, "ok");
        } catch (e) { endTransfer(t, "fail"); notify("Couldn't save", `${f.name}: ${e.message || e}`, "warn", { os: false }); }
        return;
      }
      endTransfer(t, "done");
      saveBlob(out.blob, out.name || f.name);
      notify("Download ready", `${f.name} was checked and unlocked on this device (served by ${out.via}).`, "ok");
    })
    .catch((e) => { endTransfer(t, e.name === "AbortError" ? "cancel" : "fail"); if (e.name !== "AbortError") notify("Download failed", `${f.name}: ${netErrText(e)}`, "warn", { os: false }); });
}
let drawPending = false;
function drawSoon() { if (drawPending) return; drawPending = true; requestAnimationFrame(() => { drawPending = false; drawTransfers(); }); }
function endTransfer(t, state) {
  t.state = state; if (state === "done") t.p = 1;
  drawTransfers();
  setTimeout(() => { const i = transfers.indexOf(t); if (i >= 0) transfers.splice(i, 1); drawTransfers(); }, 2500);
}
function drawTransfers() {
  const box = document.getElementById("transfers");
  if (!box) return;
  if (!transfers.length) { box.innerHTML = ""; return; }
  box.innerHTML = `<div class="list-h">Transfers</div><div class="list">${transfers.map((t) => {
    const phase = t.state === "done" ? "Done" : t.state === "cancel" ? "Cancelled" : t.state === "fail" ? "Failed" : t.state === "paused" ? "Paused" : t.dir === "up" ? (t.p < 0.2 ? "Locking on this device…" : "Uploading…") : (t.p < 0.85 ? "Downloading…" : "Checking and unlocking…");
    if (t.real) return `<div class="li tr"><span class="row-ic">${t.dir === "up" ? I.backup : I.down}</span>
      <div style="flex:1;min-width:0"><b class="ell" style="font-weight:500">${esc(t.name)}</b>
        <div class="prog"><i style="width:${(t.p * 100).toFixed(1)}%" class="${t.state === "fail" ? "cancel" : t.state}"></i></div>
        <small class="muted">${phase} · ${Math.round(t.p * 100)}% of ${fmt(t.size)}</small></div>
      ${t.state === "run" ? `<button class="icon-btn" data-tr="${t.id}" data-act="cancel" aria-label="Cancel">${I.x}</button>` : ""}</div>`;
    return `<div class="li tr"><span class="row-ic">${t.dir === "up" ? I.backup : I.down}</span>
      <div style="flex:1;min-width:0"><b class="ell" style="font-weight:500">${esc(t.name)}</b>
        <div class="prog"><i style="width:${(t.p * 100).toFixed(1)}%" class="${t.state}"></i></div>
        <small class="muted">${phase} · ${Math.round(t.p * 100)}% of ${fmt(t.size)}</small></div>
      ${t.state === "run" || t.state === "paused" ? `<button class="icon-btn" data-tr="${t.id}" data-act="${t.state === "run" ? "pause" : "play"}" aria-label="${t.state === "run" ? "Pause" : "Resume"}">${t.state === "run" ? I.pause : I.play}</button>
      <button class="icon-btn" data-tr="${t.id}" data-act="cancel" aria-label="Cancel">${I.x}</button>` : ""}</div>`;
  }).join("")}</div>`;
  box.querySelectorAll("[data-tr]").forEach((b) => b.onclick = () => {
    const t = transfers.find((x) => x.id === b.dataset.tr); if (!t) return;
    if (t.real) { if (t.abort) t.abort(); return; }
    t.state = b.dataset.act === "pause" ? "paused" : b.dataset.act === "play" ? "run" : "cancel";
    if (t.state === "run" && !ticker) ticker = setInterval(tick, 120);
    drawTransfers();
  });
}
/* Phone app: Android's web view can't save a blob by itself, so the unlocked file goes to ClearSkyFiles (MainActivity)
   in base64 pieces of 768 KB, which writes it into Downloads/Clear Sky. Returns where it went. */
async function phoneSave(blob, name) {
  const F = window.ClearSkyFiles, PIECE = 768 * 1024;
  const id = F.begin(name, blob.type || "application/octet-stream");
  if (!id) throw new Error("Couldn't create the file in Downloads");
  try {
    for (let o = 0; o < blob.size; o += PIECE) {
      const b = new Uint8Array(await blob.slice(o, o + PIECE).arrayBuffer());
      let bin = "";
      for (let i = 0; i < b.length; i += 0x8000) bin += String.fromCharCode.apply(null, b.subarray(i, i + 0x8000));
      if (!F.append(id, btoa(bin))) throw new Error("Couldn't write the file (is the phone's storage full?)");
    }
  } catch (e) { F.abort(id); throw e; }
  const where = F.finish(id);
  if (!where) throw new Error("Couldn't finish saving the file");
  return where;
}
function saveBlob(blob, name) {
  const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = name;
  document.body.appendChild(a); a.click(); setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
}
const blobs = new Map(); // real files picked this session, so downloads can return them

/* ---------- Local (desktop app): this account's download folder on this laptop (localfiles.rs) ---------- */
Object.assign(I, {
  folder: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z"/></svg>',
  open: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/></svg>',
  apps: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><rect x="4" y="4" width="6" height="6" rx="1.5"/><rect x="14" y="4" width="6" height="6" rx="1.5"/><rect x="4" y="14" width="6" height="6" rx="1.5"/><rect x="14" y="14" width="6" height="6" rx="1.5"/></svg>',
  copy: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><rect x="8" y="8" width="12" height="12" rx="2"/><path d="M16 8V6a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v8a2 2 0 0 0 2 2h2"/></svg>',
  info: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8h.01"/></svg>',
});
const LOCAL = { dir: "", files: null, err: "" };
const localArgs = () => ({ account: S.net ? S.net.name : "", root: (S.cfg && S.cfg.localRoot) || null });
async function localSave(blob, name) {
  const a = localArgs(), bytes = new Uint8Array(await blob.arrayBuffer());
  return TAURI_CORE.invoke("local_save", bytes, { headers: { "x-account": encodeURIComponent(a.account), "x-name": encodeURIComponent(name), "x-root": encodeURIComponent(a.root || "") } });
}
async function localLoad() {
  try { LOCAL.dir = await TAURI_CORE.invoke("local_dir", localArgs()); LOCAL.files = await TAURI_CORE.invoke("local_list", localArgs()); LOCAL.err = ""; }
  catch (e) { LOCAL.files = []; LOCAL.err = String(e.message || e); }
}
const localAct = (name, action) => TAURI_CORE.invoke("local_action", Object.assign(localArgs(), { name, action }));
function localRows() {
  if (LOCAL.files === null) return `<div class="empty">Loading…</div>`;
  if (LOCAL.err) return `<div class="empty">${esc(LOCAL.err)}</div>`;
  const ql = (S.ui.lq || "").trim().toLowerCase();
  const list = LOCAL.files.filter((f) => !f.name.startsWith(".") && (!ql || f.name.toLowerCase().includes(ql))).sort((a, b) => b.modified - a.modified);
  if (!list.length) return `<div class="empty">${ql ? `No files match “${esc(ql)}”.` : "Nothing here yet. Files you download from Storage are saved here."}</div>`;
  return list.map((f) => { const c = CAT[catOf(f.name)]; return `
    <div class="li click cat" data-local="${esc(f.name)}" tabindex="0" role="button" title="Click for options · right-click works too">
      <span class="ic" style="background:var(${c.c})">${c.icon()}</span>
      <div style="min-width:0;flex:1"><b class="ell">${esc(f.name)}</b><small>${fmt(f.size)} · ${ago(f.modified)}</small></div>
      <span class="end">${I.chev}</span>
    </div>`; }).join("");
}
function pageLocal() {
  setTimeout(localPaint, 0); // re-read the folder each time the page is drawn (files may change in Explorer)
  return `<div class="stagger">
    <div class="page-h"><div><h1>Local</h1><p>What you downloaded, saved on this laptop</p></div><button class="btn sm ghost desk" id="lopen">${I.folder} Open folder</button></div>
    <div id="transfers"></div>
    <div class="list">
      <div class="li"><span class="row-ic">${I.folder}</span><div style="flex:1;min-width:0"><b style="font-weight:500">Folder for ${esc(S.net ? S.net.name : "")}</b><div class="muted mono ell" style="font-size:12.5px" id="ldir">${esc(LOCAL.dir || "…")}</div></div>
        <button class="btn ghost sm" id="lchange">Change</button></div>
    </div>
    <div>
      <div class="list-h">Files</div>
      <div class="toolbar"><label class="search">${I.search}<input id="lq" type="search" placeholder="Search downloads" value="${esc(S.ui.lq || "")}" aria-label="Search downloads"></label>
        <button class="btn ghost sm" id="lref">Refresh</button></div>
      <div class="list" id="locallist">${localRows()}</div>
    </div>
    <p class="muted" style="font-size:12.5px;margin-top:12px">Each account gets its own folder. These copies are unlocked, so anyone using this Windows account can open them. The locked copies stay safe on the helpers.</p>
  </div>`;
}
async function localPaint() {
  await localLoad();
  const l = document.getElementById("locallist"); if (l) { l.innerHTML = localRows(); bindLocalRows(); }
  const d = document.getElementById("ldir"); if (d) d.textContent = LOCAL.dir;
}
function bindLocalRows() {
  $app.querySelectorAll("[data-local]").forEach((el) => {
    el.onclick = () => openLocal(el.dataset.local);
    el.oncontextmenu = (e) => { e.preventDefault(); openLocal(el.dataset.local); };
    el.onkeydown = (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); openLocal(el.dataset.local); } };
  });
}
function bindLocal() {
  if (S.page !== "local") return;
  bindLocalRows();
  const q = document.getElementById("lq");
  if (q) q.oninput = () => { S.ui.lq = q.value; const l = document.getElementById("locallist"); l.innerHTML = localRows(); bindLocalRows(); };
  document.getElementById("lref").onclick = () => { LOCAL.files = null; localPaint(); };
  const op = document.getElementById("lopen"); if (op) op.onclick = () => localAct(null, "opendir").catch((e) => toast(String(e)));
  document.getElementById("lchange").onclick = () => sheet("Local folder", `
    <p class="muted" style="margin:0 0 12px;font-size:14px">Downloads go into a folder named after your account inside this folder. Files already saved stay where they are.</p>
    <div class="field"><label for="lroot">Save inside</label><input id="lroot" value="${esc((S.cfg && S.cfg.localRoot) || "")}" placeholder="Default: your user folder\\Clear Sky" spellcheck="false"></div>
    <div class="field err" id="lrerr" hidden></div>
    <div style="display:flex;gap:10px;margin-top:12px"><button class="btn sm" id="lrsave">Save</button><button class="btn ghost sm" id="lrdef">Use the default</button></div>`, (b, close) => {
    const err = b.querySelector("#lrerr");
    const apply = async (v) => {
      const prev = S.cfg.localRoot; S.cfg.localRoot = v || "";
      try { await TAURI_CORE.invoke("local_dir", localArgs()); save(); close(); LOCAL.files = null; refresh(false); toast("Local folder changed"); }
      catch (e) { S.cfg.localRoot = prev; err.hidden = false; err.textContent = String(e.message || e); }
    };
    b.querySelector("#lrsave").onclick = () => apply(b.querySelector("#lroot").value.trim());
    b.querySelector("#lrdef").onclick = () => apply("");
  });
}
function openLocal(name) {
  const f = (LOCAL.files || []).find((x) => x.name === name); if (!f) return;
  const c = CAT[catOf(name)];
  const acts = [["open", I.open, "Open"], ["openas", I.apps, "Open with…"], ["folder", I.folder, "Show in folder"],
    ["copy", I.copy, "Copy"], ["path", I.doc, "Copy path"], ["properties", I.info, "Properties"], ["upload", I.backup, "Upload to Clear Sky"], ["delete", I.trash, "Delete"]];
  sheet(name, `
    <div class="file-hero"><span class="ic" style="background:var(${c.c})">${c.icon()}</span><div><b>${fmt(f.size)}</b><div class="muted" style="font-size:13px">${c.k} · saved ${ago(f.modified)}</div></div></div>
    <div class="actions" style="flex-wrap:wrap">${acts.map(([a, ic, l]) => `<button class="act${a === "delete" ? " danger" : ""}" data-la="${a}">${ic}<span>${l}</span></button>`).join("")}</div>`, (b, close) => {
    const run = async (a) => {
      try {
        if (a === "path") { await navigator.clipboard.writeText(LOCAL.dir + "\\" + name); toast("Path copied"); return; }
        if (a === "upload") {
          const bytes = await fetchLocal(name); close(); S.page = "storage"; save(); render(); realUpload(new File([bytes], name)); return;
        }
        if (a === "delete") {
          return confirmBox("Delete this file?", `${name} goes to the Recycle Bin on this laptop. The locked copies in Clear Sky aren't touched.`, "Delete", async () => {
            try { await localAct(name, "delete"); close(); toast("Moved to the Recycle Bin"); localPaint(); } catch (e) { toast(String(e)); }
          });
        }
        await localAct(name, a);
        if (a === "copy") toast("Copied. Paste it in any folder");
        else if (a !== "properties") close();
      } catch (e) { toast(String(e.message || e)); }
    };
    b.querySelectorAll("[data-la]").forEach((x) => x.onclick = () => run(x.dataset.la));
  });
}
/* "Upload to Clear Sky" from Local needs the bytes: read them back through the same safe name check. */
async function fetchLocal(name) { return new Uint8Array(await TAURI_CORE.invoke("local_read", Object.assign(localArgs(), { name }))); }

/* ---------- Protection (unchanged design) ---------- */
function arc(s, e, r) {
  const span = ((e - s + 24) % 24) || 24, C = 2 * Math.PI * r, len = (span / 24) * C;
  return { dash: `${len - 3} ${C}`, rot: (s / 24) * 360 - 90 };
}
function pageProtection() {
  if (!live().length) return `<div class="stagger">
    <div class="page-h"><div><h1>Protection</h1><p>Who is keeping your files safe, and when</p></div></div>
    <div class="card empty-card"><div class="cone">${I.shield}</div><h3>Nothing to protect yet</h3><p class="sub">Upload a file and you'll see its 3 hosts, their hours and every health check here.</p><button class="btn sm" data-open="upload">${I.plus} Upload files</button></div>
  </div>`;
  const netFiles = live().filter((f) => f.net);
  if (!netFiles.length) return `<div class="stagger">
    <div class="page-h"><div><h1>Protection</h1><p>Who is keeping your files safe, and when</p></div></div>
    <div class="card empty-card"><div class="cone">${I.shield}</div><h3>Only sample files so far</h3><p class="sub">Upload a real file and you'll see its 3 hosts, their hours and every health check here.</p><button class="btn sm" data-open="upload">${I.plus} Upload files</button></div>
  </div>`;
  // every device holding at least one of your files, with its hours from the network
  const SHADES = ["var(--accent)", "color-mix(in srgb, var(--accent) 55%, var(--bg))", "color-mix(in srgb, var(--accent) 25%, var(--bg))"];
  const ids = [...new Set(netFiles.flatMap((f) => (f.holders || []).filter((h) => h.rs !== "to_remove" && h.rs !== "removed").map((h) => h.id)))];
  const sim = simNow(), hr = sim.hour;
  const hm = (s) => { const [h, m] = String(s).split(":").map(Number); return h + (m || 0) / 60; };
  const HOLDERS = ids.map((id, i) => {
    const p = NET.providers[id] || {}, wins = ((p.schedule || {}).windows || []).filter((w) => !w.days || w.days.includes("*") || w.days.includes(sim.day));
    return { n: p.name || id.slice(0, 8), h: p.schedule_label || "Hours unknown", c: SHADES[i % 3], on: !!p.online_now, sched: !!p.scheduled_now,
      spans: wins.map((w) => [hm(w.start), hm(w.end) % 24]), ok: p.audits_ok || 0, fail: p.audits_fail || 0 };
  });
  const onNow = HOLDERS.filter((h) => h.on);
  const checksOk = HOLDERS.reduce((a, h) => a + h.ok, 0), checksFail = HOLDERS.reduce((a, h) => a + h.fail, 0);
  const counts = { stored: 0, staging: 0, degraded: 0, lost: 0 }; netFiles.forEach((f) => { counts[f.status] = (counts[f.status] || 0) + 1; });
  const ha = (hr / 24) * 360 - 90, hx = 110 + 78 * Math.cos(ha * Math.PI / 180), hy = 110 + 78 * Math.sin(ha * Math.PI / 180);
  const feed = (S.activity || []).slice(0, 8);
  return `<div class="stagger">
    <div class="page-h"><div><h1>Protection</h1><p>Who is keeping your files safe, and when</p></div><span class="pill ${NET.online === false ? "warn" : "ok"}">${NET.online === false ? "○ Network unreachable" : "● Live"}</span></div>
    <div class="card ring-wrap">
      <div class="ring"><svg viewBox="0 0 220 220" role="img" aria-label="24-hour coverage ring">
        <circle cx="110" cy="110" r="92" fill="none" stroke="var(--line)" stroke-width="16"/>
        ${HOLDERS.flatMap((h) => h.spans.map(([s, e]) => { const a = arc(s, e, 92); return `<circle class="arc" cx="110" cy="110" r="92" fill="none" stroke="${h.c}" stroke-width="16" stroke-linecap="round" stroke-dasharray="${a.dash}" transform="rotate(${a.rot} 110 110)"/>`; })).join("")}
        ${[0, 6, 12, 18].map((t) => { const a = (t / 24) * 2 * Math.PI - Math.PI / 2; return `<text x="${110 + 66 * Math.cos(a)}" y="${110 + 66 * Math.sin(a) + 4}" text-anchor="middle" font-size="11" fill="var(--ink-3)">${String(t).padStart(2, "0")}</text>`; }).join("")}
        <line x1="110" y1="110" x2="${hx}" y2="${hy}" stroke="var(--spark)" stroke-width="2.5" stroke-linecap="round"/>
        <circle cx="110" cy="110" r="5" fill="var(--spark)"/>
      </svg></div>
      <div>
        <h3>Your ${HOLDERS.length} helper${HOLDERS.length === 1 ? "" : "s"}</h3>
        <p class="sub">Their hours fit together like shifts. Network time ${String(Math.floor(hr)).padStart(2, "0")}:${String(Math.floor((hr % 1) * 60)).padStart(2, "0")}: ${onNow.length ? `<b>${esc(onNow.map((h) => h.n).join(", "))}</b> ${onNow.length > 1 ? "are" : "is"} on.` : "none are on."}</p>
        ${HOLDERS.map((h) => `<div class="holder"><i class="dot" style="background:${h.c};width:12px;height:12px"></i><div style="flex:1"><b>${esc(h.n)}</b><small>${esc(h.h)}</small></div>${h.on ? '<span class="pill ok">● On now</span>' : h.sched ? '<span class="pill warn">○ Off (unexpected)</span>' : '<span class="pill">○ Off (scheduled)</span>'}</div>`).join("")}
      </div>
    </div>
    <div class="grid two" style="margin-top:16px">
      <div class="card"><h3>Health checks</h3><p class="sub">Surprise checks that your helpers still have the data they hold</p><div class="big-num" style="font-size:30px">${checksOk.toLocaleString("en-IN")} <small>passed</small></div><p class="muted" style="font-size:13px;margin:10px 0 0">${checksFail} failed · ${counts.stored} of ${netFiles.length} file${netFiles.length === 1 ? "" : "s"} fully stored${counts.staging ? ` · ${counts.staging} being placed` : ""}${counts.degraded ? ` · ${counts.degraded} repairing` : ""}${counts.lost ? ` · ${counts.lost} lost` : ""}</p></div>
      <div class="card"><h3>Signed receipt</h3><p class="sub">Proof of where your files are stored</p><button class="btn ghost sm" id="verify">Verify my files now</button><p class="muted" id="vres" style="font-size:13px;margin:10px 0 0">Not checked this session</p></div>
    </div>
    <div>
      <div class="list-h">Recent activity</div>
      <div class="list feed">
        ${feed.length ? feed.map((a) => `
        <div class="li"><span class="ico pill ${a.k}" style="padding:0">${{ ok: "✓", acc: "↻", warn: "!" }[a.k] || "○"}</span><div><div>${esc(a.t)}</div><div class="t">${ago(a.at)}</div></div></div>`).join("") : `<div class="empty">Nothing yet. Copies being stored, checked and repaired show up here.</div>`}
      </div>
    </div>
  </div>`;
}

/* ---------- sheets ---------- */
function sheet(title, html, onBind, { wide = false } = {}) {
  const wrap = document.createElement("div");
  wrap.className = "scrim";
  wrap.innerHTML = `<div class="sheet ${wide ? "wide" : ""}" role="dialog" aria-modal="true" aria-label="${esc(title)}">
    <div class="grabber"></div>
    <div class="sheet-h"><h3>${esc(title)}</h3><button class="x" aria-label="Close">✕</button></div>
    <div class="sheet-b">${html}</div></div>`;
  let release = () => {};
  const close = () => { wrap.classList.add("closing"); setTimeout(() => wrap.remove(), 220); document.removeEventListener("keydown", onEsc); release(); };
  const onEsc = (e) => { if (e.key === "Escape") close(); };
  wrap.onclick = (e) => { if (e.target === wrap) close(); };
  wrap.querySelector(".x").onclick = close;
  document.addEventListener("keydown", onEsc);
  document.body.appendChild(wrap);
  release = trapFocus(wrap);
  wrap.querySelector(".x").focus();
  if (IS_PHONE && window.expandFrom) window.expandFrom(wrap.querySelector(".sheet"));
  onBind && onBind(wrap.querySelector(".sheet-b"), close);
  a11yPass(wrap);
  return close;
}

const OPEN = {
  upload() { document.getElementById("picker").click(); },
  notifs: openNotifs,
  trash: openTrash,
  devices: openDevices,
  recovery: openRecovery,
  help: openHelp,
  deleteAcct: openDelete,
  email: openEmail,
  lockNow() { locked = true; window.__lockBioAsked = false; render(); },
  network() {
    const hs = netHosts(), n = hs.length, on = hs.filter((p) => p.online_now).length, R = netRoom();
    sheet("Network", `<div class="list">
      <div class="li"><span class="k">Address</span><span class="v">${esc(netServer())}</span><span class="end"><span class="pill ${NET.online === false ? "warn" : "ok"}">${NET.online === false ? "○ Unreachable" : "● Connected"}</span></span></div>
      <div class="li"><span class="k">Account</span><span class="v">${esc(S.net.name)}</span></div>
      <div class="li"><span class="k">Helpers</span><span class="v">${on} of ${n} on right now</span></div>
      <div class="li"><span class="k">Room</span><span class="v">${R === null ? "unknown" : "about " + fmt(R) + " for new files"}</span></div>
      <div class="li"><span class="k">Network time</span><span class="v">${NET.clock ? esc(simTime(NET.clock.sim_now)) : "unknown"}${NET.clock && NET.clock.speed > 1 ? ` · demo speed ×${NET.clock.speed}` : ""}</span></div>
    </div>
    <p class="muted" style="font-size:12.5px">The network runs on a server on the internet, so this device and the helpers can be on any Wi-Fi or mobile data. Your account lives on this network: to use another one, sign out and change the address on the welcome screen.</p>
    <button class="btn ghost sm" id="nsync">Refresh now</button>`, (b) => {
      b.querySelector("#nsync").onclick = async () => {
        try { await refreshProviders(); await catchUp(); await syncFiles(); toast("Up to date"); liveRefresh(true); }
        catch (e) { toast(netErrText(e)); }
      };
    });
  },
  testNotif() { notify("Test notification", "This is how alerts from Clear Sky look.", "info"); },
  exportData() {
    const where = exportMyData(S, { files: S.files.map((f) => ({ name: f.name, size: f.size, added: new Date(f.at).toISOString(), in_trash: !!f.trashed, shared: !!f.shared })),
      devices: S.devices, email_preferences: S.emailPrefs, settings: S.cfg, notifications: S.notifs });
    toast(where || "Your data was downloaded");
  },
  emailPrefs() { openEmailPrefs(S.emailPrefs, (p) => { S.emailPrefs = p; S.data.news = !!p.news; save(); refresh(false); }); },
  cookieSettings() { openCookieSettings(); },
  dataRequest() { openDataRequest({ email: S.data.email }); },
  demoFiles() {
    let room = Math.max(0, DEMO_ROOM - used()), n = 0;
    for (const [name, size, d] of SAMPLE_FILES) {
      if (size > room || S.files.some((f) => f.name === name)) continue;
      S.files.push({ id: uid(), name, size, at: now0 - d * DAY, cat: catOf(name), trashed: 0, sample: true }); room -= size; n++;
    }
    save(); refresh(false); toast(n ? `Added ${n} sample files` : "No more sample files to add");
  },
};
for (const k of ["privacy", "terms", "cookies", "business"]) OPEN["legal:" + k] = () => openLegal(k);

function notifListHtml() {
  return S.notifs.length ? S.notifs.map((n) => `
    <div class="li ${n.read ? "" : "unread"}"><span class="g-ico ${n.k}">${{ ok: "✓", acc: "↻", warn: "!", info: "i" }[n.k] || "•"}</span>
    <div style="flex:1;min-width:0"><b style="font-weight:600">${esc(n.t)}</b><div class="muted" style="font-size:13.5px">${esc(n.b)}</div><div class="t muted" style="font-size:12px">${ago(n.at)}</div></div></div>`).join("")
    : `<div class="empty">You're all caught up.</div>`;
}
function openNotifs() {
  if (IS_PHONE && setNotifFn) return setNotifFn(true);
  sheet("Notifications", `<div class="list" id="nl">${notifListHtml()}</div>
    <div style="display:flex;gap:10px;margin-top:14px"><button class="btn ghost sm" id="nclear">Clear all</button></div>`, (b) => {
    S.notifs.forEach((n) => n.read = true); save(); updateBells();
    b.querySelector("#nclear").onclick = () => { S.notifs = []; save(); b.querySelector("#nl").innerHTML = notifListHtml(); };
  });
}

function openFile(id) {
  const f = S.files.find((x) => x.id === id); if (!f) return;
  const c = CAT[f.cat];
  const st = { stored: ["ok", "✓ Healthy"], staging: ["acc", "↻ Placing copies"], degraded: ["warn", "! Repairing"], lost: ["warn", "✗ Lost"] }[f.status] || ["", "Unknown"];
  const live = NET.online !== false;
  const hosts = (f.holders || []).map((h) => `<div class="li"><span class="row-ic">${h.type === "phone" ? I.device : I.laptop}</span><span class="v">${esc(h.name)}</span>
      <span class="end">${h.rs !== "stored" ? `<span class="pill">${esc(h.rs)}</span>` : !live ? '<span class="pill">? Unknown while offline</span>' : h.st === "online" ? '<span class="pill ok">● On now</span>' : h.sched ? '<span class="pill warn">○ Off (unexpected)</span>' : '<span class="pill">○ Off (scheduled)</span>'}</span></div>`).join("");
  sheet(f.name, `
    <div class="file-hero"><span class="ic" style="background:var(${c.c})">${c.icon()}</span><div><b>${fmt(f.size)}</b><div class="muted" style="font-size:13px">${c.k} · added ${ago(f.at)}</div></div></div>
    <div class="list">
      ${f.net && !live ? `<div class="li"><span class="k">Network</span><span class="v">Offline · last saved details, not live</span><span class="end"><span class="pill warn">○ Offline</span></span></div>` : ""}
      ${f.net && live && f.copies > 0 && f.onlineCopies === 0 ? `<div class="li"><span class="k">Right now</span><span class="v">Unavailable: all copies are offline</span><span class="end"><span class="pill warn">○ None on</span></span></div>` : ""}
      ${f.net ? `<div class="li"><span class="k">Copies</span><span class="v">${f.copies ?? 0} of ${copiesN()} stored</span><span class="end"><span class="pill ${st[0]}">${st[1]}</span></span></div>`
        : `<div class="li"><span class="k">Copies</span><span class="v">Sample file (not on the network)</span></div>`}
      <div class="li"><span class="k">Locked with</span><span class="v">AES-256 · key only on your devices</span></div>
    </div>
    ${hosts ? `<div class="list-h">Kept by</div><div class="list">${hosts}</div>` : ""}
    <div class="actions">
      <button class="act" data-a="down">${I.down}<span>Download</span></button>
      <button class="act" data-a="share">${I.link}<span>${f.shared ? "Copy link" : "Share link"}</span></button>
      <button class="act danger" data-a="trash">${I.trash}<span>Move to trash</span></button>
    </div>
    <div id="sharebox"></div>`, (b, close) => {
    b.querySelector('[data-a="down"]').onclick = () => {
      if (!f.net) { toast("This is a sample file. There's nothing on the network to download."); return; }
      close(); if (S.page !== "storage" && S.page !== "local") { S.page = "storage"; save(); render(); }
      realDownload(f); toast(TAURI_CORE ? "Downloading to Local" : "Download started");
    };
    b.querySelector('[data-a="share"]').onclick = async () => {
      const box = b.querySelector("#sharebox");
      if (!f.net) { box.innerHTML = `<div class="note" style="margin-top:12px"><span>i</span><span>This is a sample file, so there's nothing on the network to share.</span></div>`; return; }
      box.innerHTML = `<p class="muted" style="margin:12px 4px 0;font-size:13.5px">Making a link…</p>`;
      let link;
      try { link = await shareLinkReal(f.id); }
      catch (e) { box.innerHTML = `<div class="note" style="margin-top:12px"><span>!</span><span>${esc(netErrText(e))}</span></div>`; return; }
      f.shared = true; save();
      box.innerHTML = `<div class="list" style="margin-top:12px">
          <div class="li" style="flex-wrap:wrap;gap:8px"><input id="shareLink" readonly value="${esc(link)}" aria-label="Share link" style="flex:1;min-width:0;font-size:13px" onfocus="this.select()">
            <button class="btn sm" id="shareCopy">Copy</button></div></div>
        <p class="muted" style="margin:8px 4px 0;font-size:12.5px">Anyone with this link can download this one file, without an account. It's unlocked in their browser: the key is in the link after #, which never reaches the network. Send it only to people you trust.</p>
        <button class="btn ghost sm" id="shareOff" style="margin-top:10px">Turn off every link to this file</button>`;
      box.querySelector("#shareCopy").onclick = () => copy(link, "Link copied");
      box.querySelector("#shareOff").onclick = async () => {
        try { const n = await shareOffReal(f.id); f.shared = false; save(); box.innerHTML = ""; refresh(); toast(n ? "Links turned off: they no longer open the file" : "There were no links to turn off"); }
        catch (e) { toast(netErrText(e)); }
      };
    };
    b.querySelector('[data-a="trash"]').onclick = () => { f.trashed = Date.now(); save(); close(); refresh(); toast("Moved to trash · kept for 30 days"); };
  });
}

function openTrash() {
  const body = () => {
    const t = trashed();
    if (!t.length) return `<div class="empty">Trash is empty.</div>`;
    return `<p class="muted" style="margin:0 0 12px;font-size:13.5px">Files stay here for 30 days, then they're deleted from every helper for good.</p>
      <div class="list">${t.map((f) => `<div class="li"><span class="ic" style="background:var(--accent-soft);color:var(--accent);width:34px;height:34px;border-radius:10px;display:grid;place-items:center">${CAT[f.cat].icon()}</span>
        <div style="flex:1;min-width:0"><b class="ell" style="font-weight:500;display:block">${esc(f.name)}</b><small class="muted">${fmt(f.size)} · ${Math.max(0, 30 - Math.floor((Date.now() - f.trashed) / DAY))} days left</small></div>
        <button class="icon-btn" data-restore="${f.id}" aria-label="Restore">${I.restore}</button><button class="icon-btn danger" data-purge="${f.id}" aria-label="Delete forever">${I.trash}</button></div>`).join("")}</div>
      <button class="btn ghost sm" id="empty" style="margin-top:14px">Empty trash</button>`;
  };
  sheet("Trash", `<div id="tb">${body()}</div>`, (b) => {
    const bind = () => {
      b.querySelectorAll("[data-restore]").forEach((x) => x.onclick = () => { const rf = S.files.find((f) => f.id === x.dataset.restore); if (rf) rf.trashed = 0; save(); b.querySelector("#tb").innerHTML = body(); bind(); refresh(); toast("Restored"); });
      const purge = async (ids) => {
        let failed = 0;
        for (const id of ids) {
          const f = S.files.find((x) => x.id === id); if (!f) continue;
          if (!f.net) { S.files = S.files.filter((x) => x.id !== id); continue; }
          try { await deleteReal(id); } catch (err) { failed++; toast(netErrText(err)); }
        }
        save(); b.querySelector("#tb").innerHTML = body(); bind(); refresh();
        if (!failed) toast(ids.length === 1 ? "Deleted from every helper" : "Trash emptied");
      };
      b.querySelectorAll("[data-purge]").forEach((x) => x.onclick = () => confirmBox("Delete forever?", `${copiesN() === 1 ? "Its copy is" : "All " + copiesN() + " copies are"} removed from the helpers. This can't be undone.`, "Delete", () => purge([x.dataset.purge])));
      const e = b.querySelector("#empty"); if (e) e.onclick = () => confirmBox("Empty trash?", `${trashed().length} files will be deleted from every helper. This can't be undone.`, "Empty trash", () => purge(trashed().map((f) => f.id)));
    };
    bind();
  });
}

function openDevices() {
  const body = () => `<div class="list">${S.devices.map((d) => `<div class="li"><span class="row-ic">${d.kind === "phone" ? I.device : I.laptop}</span>
    <div style="flex:1"><b style="font-weight:500">${esc(d.name)}</b><div class="muted" style="font-size:13px">${d.me ? "This device · " : ""}${esc(d.seen)}</div></div>
    ${d.me ? '<span class="pill ok">You</span>' : `<button class="btn ghost sm" data-out="${d.id}">Sign out</button>`}</div>`).join("")}</div>
    ${S.devices.length > 1 ? `<button class="btn ghost sm" id="outAll" style="margin-top:14px">Sign out all other devices</button>` : ""}
    <p class="muted" style="font-size:12.5px">Signing a device out removes its saved session. It can't open your files again without your password.</p>`;
  sheet("Signed-in devices", `<div id="db">${body()}</div>`, (b) => {
    const bind = () => {
      b.querySelectorAll("[data-out]").forEach((x) => x.onclick = () => { const d = S.devices.find((y) => y.id === x.dataset.out); S.devices = S.devices.filter((y) => y !== d); save(); b.querySelector("#db").innerHTML = body(); bind(); refresh(false); notify("Device signed out", d.name, "info"); });
      const a = b.querySelector("#outAll"); if (a) a.onclick = () => confirmBox("Sign out everywhere else?", "Every other device will need your password again.", "Sign out others", () => { S.devices = S.devices.filter((y) => y.me); save(); b.querySelector("#db").innerHTML = body(); bind(); refresh(false); });
    };
    bind();
  });
}

const WORDS = "amber anchor apple arrow aster autumn bamboo banyan beacon berry birch blossom breeze brook canyon cedar cherry cinder clover coral cotton crystal dawn delta desert dune echo ember fable falcon feather fern field flint forest frost garden ginger glacier harbor hazel heron honey horizon indigo iris island ivory jasmine juniper kettle kiwi lagoon lantern lemon lily lotus maple meadow mango marble meteor mint monsoon moss nectar needle oak ocean olive orbit orchid otter palm pebble pepper pine planet plum pond poppy prism quartz quill rain raven reed river robin saffron sage sail sand shadow silver sky slate spark spruce star stone storm summit sun swan thistle thunder tide tulip valley velvet violet walnut willow winter".split(" ");
/* The recovery kit is a small file holding your keys (not your password). Sign in → "Use your recovery kit" opens it. */
function openRecovery() {
  const kit = recoveryKitJson();
  sheet("Recovery kit", `
    <p class="muted" style="margin:0 0 12px;font-size:14px">Your password can't be reset. The recovery kit is the only other way back into your files if you forget it. Save it somewhere offline, like a USB stick.</p>
    <div class="note" style="margin:0 0 12px"><span>!</span><span>Anyone with this file can open your files. Don't email it or put it in a shared folder.</span></div>
    ${kit ? "" : `<p class="field err">The kit can only be made right after you type your password. Sign out and in again, then come back here.</p>`}
    <div style="display:flex;gap:10px;flex-wrap:wrap">
      <button class="btn sm" id="rsave" ${kit ? "" : "disabled"}>Save recovery kit</button>
      <button class="btn ghost sm" id="rdone" ${kit ? "" : "disabled"}>I've saved it</button>
    </div>`, (b, close) => {
    b.querySelector("#rsave").onclick = () => saveBlob(new Blob([kit], { type: "application/json" }), "backslash-zero-recovery-kit.json");
    b.querySelector("#rdone").onclick = () => { delete S.cfg.recoveryWords; S.cfg.recoverySaved = true; save(); close(); refresh(false); toast("Recovery kit marked as saved"); };
  });
}

function openHelp() {
  const faq = [
    ["Can anyone read my files?", "No. Files are locked on your device before they leave it. Helpers and our servers only ever hold scrambled copies."],
    copiesN() === 1
      ? ["What if a helper's device breaks?", "We check your file's copy all the time. Right now the network keeps one copy of each file, so if that helper's device breaks the file is lost. Keep your own copy of anything important."]
      : ["What if a helper's device breaks?", "We check copies all the time. If one is lost or damaged, a new copy is made on another helper automatically."],
    ["What if I lose my phone?", "Sign in on any other device with your password and your files are all there."],
    ["What if I forget my password?", "Use your recovery kit. Without it nobody, including us, can unlock your files."],
    copiesN() === 1
      ? ["How many copies?", "One, for now. It goes to a helper whose device is on when you upload (the network's own cloud helper only when nobody else is on), and moves back to a person's device once one is on. While that helper is off, the file can't be downloaded."]
      : [`Why ${copiesN()} copies?`, `The ${copiesN()} helpers are usually on at different times of day, so together they cover all 24 hours. If one goes offline unexpectedly, a new copy is made on someone else.`],
  ];
  sheet("Help & about", `
    <div class="faq">${faq.map(([q, a]) => `<details><summary>${q}</summary><p>${a}</p></details>`).join("")}</div>
    <div class="list-h">Contact</div>
    <div class="list"><div class="li"><span class="row-ic">${I.mail}</span><span class="v">Email</span><span class="end">${bizVal(BUSINESS.supportEmail)}</span></div>
      <div class="li"><span class="row-ic">${I.help}</span><span class="v">Grievance Officer</span><span class="end">${bizVal(BUSINESS.grievanceEmail)}</span></div></div>
    <div class="list-h">Legal</div>
    ${legalFooter()}
    <div class="about"><div class="logo"><img src="logo.png" alt=""></div><b>Clear Sky</b><span class="muted">Version 0.2.1 · Hack With Hyderabad 4.0</span></div>`, (b) => bindLegalLinks(b));
}

function openDelete() {
  sheet("Delete account", `
    <p style="margin:0 0 10px">This permanently deletes your account and <b>all ${live().length + trashed().length} files</b>, including every copy on every helper, and stops all emails. It can't be undone. Want a copy first? <button class="linkbtn" data-open-x="exportData">Download my data</button>.</p>
    <div class="field"><label for="delc">Type DELETE to confirm</label><input id="delc" autocomplete="off" autocapitalize="characters"></div>
    <button class="btn danger-btn" id="delgo" disabled style="margin-top:14px;width:100%">Delete my account</button>`, (b, close) => {
    const inp = b.querySelector("#delc"), go_ = b.querySelector("#delgo");
    b.querySelector("[data-open-x]").onclick = () => OPEN.exportData();
    inp.oninput = () => go_.disabled = inp.value.trim() !== "DELETE";
    go_.onclick = async () => {
      go_.disabled = true; go_.textContent = "Deleting your files from every helper…";
      try { for (const f of S.files.filter((x) => x.net)) await deleteReal(f.id); }
      catch (e) { go_.disabled = false; go_.textContent = "Delete my account"; toast(netErrText(e)); return; }
      close(); if (DEMO_ON) return demoExit(); netForget(); try { localStorage.removeItem("bz-req"); } catch {} for (const k of Object.keys(S)) delete S[k]; Object.assign(S, { stage: "welcome", kind: null, data: {}, page: "profile" }); locked = false; render(); toast("Account and files deleted");
    };
  });
}

function confirmBox(title, body, okLabel, onOk) {
  sheet(title, `<p style="margin:0 0 16px">${esc(body)}</p><div style="display:flex;gap:10px;justify-content:flex-end"><button class="btn ghost sm" id="cno">Cancel</button><button class="btn sm danger-btn" id="cyes">${esc(okLabel)}</button></div>`, (b, close) => {
    b.querySelector("#cno").onclick = close;
    if (IS_PHONE && window.holdToConfirm) holdToConfirm(b.querySelector("#cyes"), () => { close(); onOk(); });
    else b.querySelector("#cyes").onclick = () => { close(); onOk(); };
  });
}

function setupPin(onDone) {
  let first = "";
  sheet("Set a 4-digit PIN", `<p class="muted" id="ptxt" style="margin:0 0 14px">Choose a PIN you'll enter to open the app.</p>
    <div class="otp" style="max-width:260px">${[0, 1, 2, 3].map((i) => `<input inputmode="numeric" type="password" maxlength="1" aria-label="PIN digit ${i + 1}">`).join("")}</div>
    <p class="field err" id="perr" style="min-height:18px"></p>`, (b, close) => {
    const boxes = [...b.querySelectorAll("input")]; boxes[0].focus();
    const reset = () => { boxes.forEach((x) => x.value = ""); boxes[0].focus(); };
    boxes.forEach((x, i) => {
      x.onkeydown = (e) => { if (e.key === "Backspace" && !x.value && boxes[i - 1]) boxes[i - 1].focus(); };
      x.oninput = async () => {
        x.value = x.value.replace(/\D/g, ""); if (x.value && boxes[i + 1]) boxes[i + 1].focus();
        const pin = boxes.map((y) => y.value).join("");
        if (pin.length < 4) return;
        if (!first) { first = pin; b.querySelector("#ptxt").textContent = "Enter it again to confirm."; reset(); return; }
        if (pin !== first) { b.querySelector("#perr").textContent = "PINs didn't match. Start again."; first = ""; b.querySelector("#ptxt").textContent = "Choose a PIN you'll enter to open the app."; reset(); return; }
        S.cfg.pinHash = await hashPin(pin); S.cfg.lockOn = true; save(); close(); onDone && onDone(true);
      };
    });
  });
}

/* ---------- helpers ---------- */
function copy(text, msg) {
  (navigator.clipboard ? navigator.clipboard.writeText(text) : Promise.reject()).then(() => toast(msg), () => toast("Couldn't copy. Select the text instead."));
}
function refresh(scroll = true) {
  const main = document.querySelector(".main"), y = main ? main.scrollTop : 0;
  render();
  const m = document.querySelector(".main"); if (m && !scroll) m.scrollTop = y; else if (m) m.scrollTop = y;
}

/* ---------- sliding glass tab indicator (mobile) ---------- */
let prevTab = -1;
function slideIndicator() {
  const ind = document.querySelector(".pill-ind"), tabs = [...document.querySelectorAll(".pill-tab")];
  if (!ind || !tabs.length) return;
  const idx = Math.max(0, TAB_PAGES.findIndex((p) => p.id === S.page));
  const x = (i) => tabs[i].offsetLeft - ind.offsetLeft;
  const from = prevTab < 0 ? idx : prevTab;
  ind.style.transition = "none";
  ind.style.transform = `translateX(${x(from)}px)`;
  void ind.offsetWidth; // commit the start position before animating
  ind.style.transition = "";
  ind.style.transform = `translateX(${x(idx)}px)`;
  if (from !== idx) { ind.classList.remove("squish"); void ind.offsetWidth; ind.classList.add("squish"); }
  prevTab = idx;
}

/* Drag the glass bubble with a finger (Apple Music style): it follows the finger,
   lights up the tab underneath, and snaps to the nearest tab on release. */
let swallowClick = false;
function bindPillDrag() {
  const pills = document.querySelector(".pills"), ind = document.querySelector(".pill-ind");
  if (!pills || !ind) return;
  const tabs = [...pills.querySelectorAll(".pill-tab")];
  const pos = tabs.map((t) => t.offsetLeft - ind.offsetLeft), max = pos[pos.length - 1], min = pos[0];
  const nearest = (x) => pos.reduce((best, p, i) => Math.abs(p - x) < Math.abs(pos[best] - x) ? i : best, 0);
  let start = null;
  pills.onpointerdown = (e) => {
    if (e.button > 0) return;
    const cur = new DOMMatrix(getComputedStyle(ind).transform).m41;
    start = { x: e.clientX, base: cur, moved: false, id: e.pointerId };
    ind.classList.add("held");
  };
  pills.onpointermove = (e) => {
    if (!start || e.pointerId !== start.id) return;
    const dx = e.clientX - start.x;
    if (!start.moved && Math.abs(dx) < 6) return;
    if (!start.moved) { start.moved = true; ind.classList.add("drag"); try { pills.setPointerCapture(e.pointerId); } catch { /* capture is a nicety */ } }
    // follow the finger, with a rubber-band beyond the ends
    let x = start.base + dx;
    if (x < min) x = min + (x - min) / 3; else if (x > max) x = max + (x - max) / 3;
    ind.style.transition = "none";
    ind.style.transform = `translateX(${x}px)`;
    const n = nearest(Math.min(max, Math.max(min, x)));
    tabs.forEach((t, i) => t.classList.toggle("on", i === n));
  };
  const end = (e) => {
    if (!start || e.pointerId !== start.id) return;
    ind.classList.remove("held", "drag");
    if (start.moved) {
      swallowClick = true; setTimeout(() => swallowClick = false, 50);
      const x = new DOMMatrix(getComputedStyle(ind).transform).m41, n = nearest(Math.min(max, Math.max(min, x)));
      ind.style.transition = "";
      ind.style.transform = `translateX(${pos[n]}px)`;
      if (TAB_PAGES[n].id !== S.page) {
        prevTab = n;
        setTimeout(() => navTo(TAB_PAGES[n].id), 200);
      }
    }
    start = null;
  };
  pills.onpointerup = end;
  pills.onpointercancel = end;
}

/* ---------- bindings ---------- */
function bindFileRows() {
  $app.querySelectorAll("[data-file]").forEach((el) => {
    el.onclick = () => openFile(el.dataset.file);
    el.onkeydown = (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); openFile(el.dataset.file); } };
  });
}
/* phone navigation: Storage pushes in from the right, Home pops it back out */
function navTo(page) {
  if (S.page === page) return;
  if (!IS_PHONE) { S.page = page; save(); render(); document.querySelector(".main").scrollTop = 0; return; }
  if (window.revealPage) revealPage();
  if (page === "storage") { pushAnim = true; S.page = page; save(); render(); return; }
  const sp = document.getElementById("stackStorage");
  S.page = page; save(); slideIndicator();
  document.querySelectorAll(".pill-tab").forEach((t, i) => t.classList.toggle("on", TAB_PAGES[i].id === page));
  if (sp) sp.classList.remove("open");
  const pb = document.getElementById("pillbar"); if (pb) pb.classList.remove("st-open");
  setTimeout(() => { if (S.page === page) render(); }, 520);
}
/* Home <-> Storage: the Storage page and the bottom bar follow the finger 1:1, then settle by position + flick speed */
function bindSwipe() {
  if (!IS_PHONE || window.__swipeBound) return; window.__swipeBound = true;
  const NOSTART = "input,select,textarea,.chips,.pills,.sl-pills,.scrim,.prof-panel,[data-nodrag]";
  const atFirst = () => { const tr = document.getElementById("slTrack"); return !tr || (tr.scrollLeft < 4 && slSlide === 0); };
  window.__pgWants = (dx) => S.stage === "done" && ((S.page === "home" && dx < 0) || (S.page === "storage" && dx > 0 && atFirst()));
  let g = null;
  const parts = () => { const pb = document.getElementById("pillbar"); return { sp: document.getElementById("stackStorage"), pb, a: pb && pb.querySelector(".pills"), b: pb && pb.querySelector(".sl-pills") }; };
  const setP = (P, p) => {
    P.sp.style.transform = `translateX(${(1 - p) * 104}%)`; P.sp.style.boxShadow = `-18px 0 40px rgba(0,0,0,${0.18 * p})`;
    P.a.style.transform = `translateX(${-125 * p}%)`; P.a.style.opacity = 1 - p;
    P.b.style.transform = `translateX(${125 * (1 - p)}%)`; P.b.style.opacity = p;
  };
  const clearInline = (P) => { [P.sp, P.a, P.b].forEach((e) => { e.style.transition = e.style.transform = e.style.opacity = e.style.boxShadow = ""; }); P.sp.style.visibility = ""; };
  document.addEventListener("touchstart", (e) => {
    g = null; if (S.stage !== "done" || locked || profOpen || document.querySelector(".scrim") || e.touches.length !== 1 || e.target.closest(NOSTART)) return;
    const t = e.touches[0]; g = { x: t.clientX, y: t.clientY, mode: null, x0: 0, p: 0, lx: t.clientX, lt: performance.now(), v: 0 };
  }, { passive: true });
  document.addEventListener("touchmove", (e) => {
    if (!g || g.mode === "no") return; const t = e.touches[0], dx = t.clientX - g.x, dy = t.clientY - g.y, P = parts(); if (!P.sp || !P.a || !P.b) { g = null; return; }
    if (!g.mode) {
      if (Math.abs(dx) < 8 && Math.abs(dy) < 8) return;
      if (Math.abs(dy) > Math.abs(dx) * 0.8 || !window.__pgWants(dx)) { g.mode = "no"; return; }
      g.mode = S.page === "home" ? "open" : "close"; g.x0 = t.clientX;
      if (g.mode === "open") { P.sp.innerHTML = pageStoragePhone(); P.sp.removeAttribute("inert"); }
      P.sp.style.visibility = "visible"; [P.sp, P.a, P.b].forEach((el) => { el.style.transition = "none"; });
    }
    const f = Math.max(0, Math.min(1, (g.mode === "open" ? g.x0 - t.clientX : t.clientX - g.x0) / innerWidth));
    g.p = g.mode === "open" ? f : 1 - f; setP(P, g.p);
    const now = performance.now(); if (now - g.lt > 16) { g.v = (t.clientX - g.lx) / (now - g.lt); g.lx = t.clientX; g.lt = now; }
  }, { passive: true });
  const end = () => {
    const w = g; g = null; if (!w || !w.mode || w.mode === "no") return; const P = parts(); if (!P.sp) return;
    const open = w.mode === "open", v = w.v, commit = open ? (w.p > 0.35 || v < -0.45) : (w.p < 0.65 || v > 0.45);
    clearInline(P); // the CSS transition now carries it from where the finger left it
    if (open && commit) { P.sp.classList.add("open"); P.pb.classList.add("st-open"); S.page = "storage"; save(); setTimeout(() => { if (S.page === "storage") render(); }, 520); }
    else if (open) { setTimeout(() => { if (S.page === "home") { P.sp.innerHTML = ""; P.sp.setAttribute("inert", ""); } }, 560); }
    else if (commit) navTo("home");
  };
  document.addEventListener("touchend", end, { passive: true }); document.addEventListener("touchcancel", end, { passive: true });
}
function bindStackPage() {
  bindSwipe();
  const sp = document.getElementById("stackStorage");
  if (pushAnim && sp) { void sp.offsetWidth; setTimeout(() => { sp.classList.add("open"); const pb = document.getElementById("pillbar"); if (pb) pb.classList.add("st-open"); }, 30); pushAnim = false; } // timer, not rAF: still runs if the page is momentarily hidden
  const tr = document.getElementById("slTrack"); if (!tr) return;
  const back = document.getElementById("stBack"); if (back) back.onclick = () => navTo("home");
  const tabs = [...document.querySelectorAll(".sl-tab")], ind = document.querySelector(".sl-ind");
  const sync = () => {
    const w = tr.clientWidth || 1, f = tr.scrollLeft / w, n = Math.max(0, Math.min(tabs.length - 1, Math.round(f)));
    const pt = tabs.length > 1 ? tabs[1].offsetLeft - tabs[0].offsetLeft : 88; ind.style.transform = `translateX(${f * pt}px)`;
    if (n !== slSlide || !tabs[n].classList.contains("on")) { slSlide = n; tabs.forEach((t, i) => { t.classList.toggle("on", i === n); t.setAttribute("aria-selected", i === n); }); }
  };
  tr.style.scrollBehavior = "auto"; tr.scrollLeft = slSlide * tr.clientWidth; sync(); tr.style.scrollBehavior = "";
  tr.addEventListener("scroll", () => requestAnimationFrame(sync), { passive: true });
  let drag = null, swallow = false;
  tabs.forEach((t) => t.onclick = () => { if (!swallow) tr.scrollTo({ left: +t.dataset.sl * tr.clientWidth, behavior: "smooth" }); });
  // slide it with a finger: the glass lens follows the finger and the page scrubs with it, then snaps to the nearest section
  const bar = document.querySelector(".sl-pills"), pitch = tabs.length > 1 ? tabs[1].offsetLeft - tabs[0].offsetLeft : 1;
  bar.onpointerdown = (e) => { if (e.button > 0) return; drag = { x: e.clientX, f: tr.scrollLeft / tr.clientWidth, moved: false, id: e.pointerId }; };
  bar.onpointermove = (e) => {
    if (!drag || e.pointerId !== drag.id) return;
    const dx = e.clientX - drag.x;
    if (!drag.moved && Math.abs(dx) < 6) return;
    if (!drag.moved) { drag.moved = true; tr.style.scrollSnapType = "none"; tr.style.scrollBehavior = "auto"; if (ind) ind.classList.add("drag"); try { bar.setPointerCapture(e.pointerId); } catch { /* nicety */ } }
    tr.scrollLeft = Math.max(0, Math.min(2, drag.f + dx / pitch)) * tr.clientWidth;
  };
  const endDrag = (e) => {
    if (!drag || e.pointerId !== drag.id) return;
    const d = drag; drag = null;
    if (!d.moved) return;
    swallow = true; setTimeout(() => swallow = false, 60);
    if (ind) ind.classList.remove("drag");
    const n = Math.round(tr.scrollLeft / tr.clientWidth);
    tr.style.scrollBehavior = ""; tr.style.scrollSnapType = "";
    tr.scrollTo({ left: n * tr.clientWidth, behavior: "smooth" });
  };
  bar.onpointerup = endDrag; bar.onpointercancel = endDrag;
}
function bindApp() {
  if (!NET.encKey) { bindUnlock(); return; }
  if (locked) { if (S.pinReset) bindForgot(); else bindLock(); return; }
  if (!NET.started) setTimeout(netAfterUnlock, 0);
  if (TAURI_CORE) bindLocal();
  bindLegalLinks($app);
  document.onkeydown = null;
  slideIndicator();
  bindPillDrag();
  bindThemePicker();
  updateBells();
  drawTransfers();
  if (IS_PHONE) {
    const panel = document.getElementById("profPanel"), scrim = document.getElementById("profScrim"), av = document.getElementById("avatarBtn");
    const np = document.getElementById("notifPanel"), ns = document.getElementById("notifScrim");
    const setNotif = (on) => {
      if (on) { setProf(false); np.querySelector("#nl").innerHTML = notifListHtml(); }
      notifOpen = on; np.classList.toggle("open", on); ns.classList.toggle("open", on); on ? np.removeAttribute("inert") : np.setAttribute("inert", ""); if (on) { np.scrollTop = 0; S.notifs.forEach((n) => n.read = true); save(); updateBells(); }
    };
    setNotifFn = setNotif;
    document.getElementById("notifClose").onclick = ns.onclick = () => setNotif(false);
    document.getElementById("nclear").onclick = () => { S.notifs = []; save(); np.querySelector("#nl").innerHTML = notifListHtml(); };
    const setProf = (on) => { if (on && notifOpen) setNotif(false); profOpen = on; panel.classList.toggle("open", on); scrim.classList.toggle("open", on); on ? panel.removeAttribute("inert") : panel.setAttribute("inert", ""); av.setAttribute("aria-expanded", on); if (on) panel.scrollTop = 0; };
    av.onclick = () => setProf(!profOpen);
    document.getElementById("profClose").onclick = scrim.onclick = () => setProf(false);
  }
  $app.querySelectorAll("[data-page]").forEach((b) => b.onclick = () => { if (!swallowClick) navTo(b.dataset.page); });
  if (IS_PHONE) bindStackPage();
  $app.querySelectorAll("[data-open]").forEach((el) => {
    const fn = () => OPEN[el.dataset.open] && OPEN[el.dataset.open]();
    el.onclick = fn;
    el.onkeydown = (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); fn(); } };
  });
  const so = document.getElementById("signout"); if (so) so.onclick = () => confirmBox("Sign out?", "This laptop forgets your keys. You'll need your password or recovery kit to sign in again.", "Sign out", () => { locked = false; signOut(); });

  // profile
  $app.querySelectorAll("[data-f]").forEach((inp) => inp.onchange = () => { S.data[inp.dataset.f] = inp.value.trim(); save(); toast("Saved"); if (inp.dataset.f === "name") refresh(false); });
  $app.querySelectorAll("[data-t]").forEach((inp) => inp.onchange = () => { S.data[inp.dataset.t] = inp.checked; save(); });
  const st = document.getElementById("stayToggle");
  if (st) st.onchange = () => {
    S.cfg.stay = st.checked; save();
    if (st.checked) rememberSave(); else rememberClear();
    refresh(false); toast(st.checked ? "You'll stay signed in on this laptop" : "The app will ask for your password next time");
  };
  const bt = document.getElementById("bioToggle");
  if (bt) bt.onchange = async () => {
    if (bt.checked) { try { await bioEnable(); toast("Fingerprint unlock is on"); } catch (x) { bt.checked = false; toast(/cancel|negative|user/i.test(x.message) ? "Cancelled" : "Couldn't turn it on. " + x.message); } }
    else { bioDisable(); save(); toast("Fingerprint unlock is off"); }
    refresh(false);
  };
  const lt = document.getElementById("lockToggle");
  if (lt) lt.onchange = () => {
    if (lt.checked) { lt.checked = false; setupPin(() => { refresh(false); toast("App lock is on"); }); }
    else { S.cfg.lockOn = false; S.cfg.pinHash = ""; save(); refresh(false); toast("App lock is off"); }
  };
  const la = document.getElementById("lockAfter"); if (la) la.onchange = () => { S.cfg.lockAfter = +la.value; save(); };
  const on = document.getElementById("osNotif");
  if (on) on.onchange = async () => {
    S.cfg.osNotif = on.checked; save();
    if (on.checked && !window.__TAURI__ && "Notification" in window && Notification.permission === "default") Notification.requestPermission();
  };

  // storage
  $app.querySelectorAll("[data-cat]").forEach((el) => {
    const open = () => { S.ui.filter = el.dataset.cat; save(); if (IS_PHONE) { slSlide = 1; refresh(false); return; } refresh(false); document.getElementById("files-anchor").scrollIntoView({ behavior: "smooth", block: "start" }); };
    el.onclick = open; el.onkeydown = (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); open(); } };
  });
  const bindFiles = bindFileRows;
  bindFiles();
  const q = document.getElementById("q");
  if (q) q.oninput = () => { S.ui.q = q.value; save(); document.getElementById("filelist").innerHTML = fileRows(); bindFiles(); };
  const so_ = document.getElementById("sort");
  if (so_) so_.onchange = () => { S.ui.sort = so_.value; save(); document.getElementById("filelist").innerHTML = fileRows(); bindFiles(); };
  $app.querySelectorAll("[data-filter]").forEach((b) => b.onclick = () => {
    S.ui.filter = b.dataset.filter; save();
    $app.querySelectorAll("[data-filter]").forEach((x) => { x.classList.toggle("on", x === b); x.setAttribute("aria-selected", x === b); });
    document.getElementById("filelist").innerHTML = fileRows(); bindFiles();
  });
  const bo = document.getElementById("backupOn");
  if (bo) bo.onchange = () => { S.cfg.backupOn = bo.checked; save(); refresh(false); if (bo.checked) toast("Auto-backup is on"); };
  $app.querySelectorAll("[data-folder]").forEach((b) => b.onclick = () => {
    const f = b.dataset.folder, fs = S.cfg.folders;
    S.cfg.folders = fs.includes(f) ? fs.filter((x) => x !== f) : [...fs, f]; save(); b.classList.toggle("on");
  });
  for (const id of ["wifiOnly", "charging"]) { const el = document.getElementById(id); if (el) el.onchange = () => { S.cfg[id] = el.checked; save(); }; }
  const bn = document.getElementById("backupNow");
  if (bn) bn.onclick = () => {
    // Watching folders needs the phone/desktop file-system plugin; until then, "Back up now" means "pick what to back up".
    S.cfg.lastBackup = Date.now(); save();
    document.getElementById("picker").click();
  };

  // upload picker (real file picker; the upload itself is simulated)
  const picker = document.getElementById("picker");
  picker.onchange = () => {
    const files = [...picker.files]; picker.value = "";
    if (!files.length) return;
    if (emailState() === "required") { OPEN.email(); toast("Verify your email first. Uploads are paused until then."); return; }
    const free = netFree(), total = files.reduce((a, f) => a + f.size, 0);
    if (free !== null && total > free) { notify("Not enough room on the network", `These files need ${fmt(total)} but the hosts only have ${fmt(free)} free right now. Try fewer files, or again when more hosts are on.`, "warn", { os: false }); return; }
    for (const f of files) realUpload(f);
    if (S.page !== "storage") { S.page = "storage"; save(); render(); }
    toast(files.length === 1 ? "Uploading 1 file" : `Uploading ${files.length} files`);
  };

  // protection
  const vf = document.getElementById("verify");
  if (vf) vf.onclick = () => {
    const r = document.getElementById("vres"), files = live().filter((f) => f.net);
    vf.disabled = true; r.textContent = `Asking the helpers to prove they hold ${files.length} file${files.length === 1 ? "" : "s"}…`;
    (async () => {
      const tally = { pass: 0, offline_expected: 0, pending: 0, fail: 0, offline_unexpected: 0 }; let receipts = 0, errs = 0;
      for (const f of files) {
        try { const v = await verifyReal(f.id); v.holders.forEach((h) => { tally[h.result] = (tally[h.result] || 0) + 1; }); if (v.receiptOk) receipts++; }
        catch (e) { errs++; if (e.code === "OFFLINE") break; }
      }
      vf.disabled = false;
      const bad = tally.fail + tally.offline_unexpected;
      if (errs && !tally.pass) { r.innerHTML = `<span class="pill warn">! Couldn't check</span> ${esc(NET.online === false ? "The network can't be reached." : "Try again in a moment.")}`; return; }
      r.innerHTML = `<span class="pill ${bad ? "warn" : "ok"}">${bad ? "! " + bad + " copy problem" + (bad > 1 ? "s" : "") : "✓ Every reachable copy passed"}</span>
        ${tally.pass} passed${tally.offline_expected ? ` · ${tally.offline_expected} off by schedule` : ""}${tally.pending ? ` · ${tally.pending} still being placed` : ""} · ${receipts} of ${files.length} signed receipt${files.length === 1 ? "" : "s"} verified`;
      notify(bad ? "Some copies need repair" : "Files verified", bad ? `${bad} cop${bad > 1 ? "ies" : "y"} failed. The network repairs them automatically.` : `${tally.pass} copies proved they're intact.`, bad ? "warn" : "ok", { os: false });
      try { await syncFiles(); } catch { /* fine */ }
    })();
  };
}

/* ---------- boot ---------- */
function bootApp() {
if (S.stage === "done" && S.kind !== "company") { defaults(); if (S.cfg.lockOn && S.cfg.pinHash) locked = true; }
if (!DEMO_ON && S.stage === "done" && S.kind !== "company" && S.net && S.net.token && TAURI_CORE) {
  // desktop app: open with the saved keys (no password)
  const say = (t) => { $app.innerHTML = `<div class="onb lock"><div class="onb-card enter" style="max-width:400px"><div class="lock-ic">${I.key}</div><h1 id="main" tabindex="-1" style="font-size:24px;text-align:center">Opening Clear Sky</h1><p class="lede" style="text-align:center;margin:0">${esc(t)}</p></div></div>`; };
  say("Signing you in…");
  (async () => {
    await rememberRestore().catch(() => false);
    render();
  })();
} else render();
}
// phone: if the network can't be reached, offer the demo or another address instead of a broken app (demo.js)
if (!DEMO_ON && IS_PHONE_APP) offlineGate(bootApp); else bootApp();
