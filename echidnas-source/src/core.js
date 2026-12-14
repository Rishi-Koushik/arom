/* Echidna’s Source: shared core.
   Copied from the requester app (bz-app/src/app.js + user.js) so both apps look and behave the same:
   themes, icons, glass notifications, app lock, sheets, recovery kit, the draggable mobile tab bar.
   host.js (loaded after this file) defines S, PAGES, render(), signOut() and the screens. */

const $app = document.getElementById("app");
const tauri = window.__TAURI__ && window.__TAURI__.core;
const STORE_KEY = "bz-host";

/* ---------- themes: system / light / dark / black (extra dark) ---------- */
const THEMES = [["system", "System", "sys"], ["light", "Light", "light"], ["dark", "Dark", "dark"], ["black", "Extra dark", "black"],
  ...([["sea", "Deep sea", "p-sea"], ["rose", "Rose marble", "p-rose"], ["stone", "Stone indigo", "p-stone"], ["basalt", "Basalt", "p-basalt"], ["lilac", "Lilac plum", "p-lilac"], ["riso", "Riso teal", "p-riso"], ["clay", "Raw clay", "p-clay"], ["petrol", "Petrol ivory", "p-petrol"], ["exp1", "Exp 1", "p-exp1"], ["exp2", "Exp 2", "p-exp2"], ["exp3", "Exp 3", "p-exp3"], ["exp4", "Exp 4", "p-exp4"], ["exp5", "Exp 5", "p-exp5"], ["exp6", "Exp 6", "p-exp6"], ["exp7", "Exp 7", "p-exp7"], ["exp8", "Exp 8", "p-exp8"]])];
const mq = window.matchMedia("(prefers-color-scheme: dark)");
let themeMem = "system";
function themePref() { try { return localStorage.getItem("bz-theme") || themeMem; } catch { return themeMem; } }
function applyTheme() {
  const p = themePref();
  document.documentElement.dataset.theme = p === "system" ? (mq.matches ? "dark" : "light") : p;
}
// the theme is a preference: only stored if the person allowed preferences (legal.js)
function setTheme(p) { themeMem = p; try { if (prefsAllowed()) localStorage.setItem("bz-theme", p); else localStorage.removeItem("bz-theme"); } catch { /* keep in memory */ } applyTheme(); }
mq.addEventListener("change", applyTheme);
applyTheme();
function themePicker() {
  const cur = themePref();
  const btn = ([id, label, sw]) => `<button type="button" role="radio" aria-checked="${cur === id}" class="${cur === id ? "on" : ""}" data-theme-set="${id}"><span class="swatch ${sw}"></span>${label}</button>`;
  // fewer choices at a time (Hick's law): groups open one at a time
  const G = [["Base", (t) => ["system", "light", "dark", "black"].includes(t[0])], ["Palettes", (t) => /^(sea|rose|stone|basalt|lilac|riso|clay|petrol)$/.test(t[0])], ["60 / 30 / 10", (t) => /^exp/.test(t[0])]];
  const texCur = window.TEX ? TEX.get() : "none";
  return `<div class="tgroups" role="radiogroup" aria-label="Appearance">${G.map(([n, f], i) => `<details class="tgroup" ${i === 0 ? "open" : ""}><summary>${n}</summary><div class="seg">${THEMES.filter(f).map(btn).join("")}</div></details>`).join("")}
    ${window.TEX ? `<details class="tgroup"><summary>Background texture<em id="texName">${(TEX.list.find((t) => t[0] === texCur) || [])[1] || ""}</em></summary><div class="seg tex">${TEX.list.map(([id, l]) => `<button type="button" class="${texCur === id ? "on" : ""}" data-tex-set="${id}">${l}</button>`).join("")}</div></details>` : ""}</div>`;
}
function bindThemePicker() {
  $app.querySelectorAll("[data-theme-set]").forEach((b) => b.onclick = () => {
    setTheme(b.dataset.themeSet);
    $app.querySelectorAll("[data-theme-set]").forEach((x) => { const on = x === b; x.classList.toggle("on", on); x.setAttribute("aria-checked", on); });
  });
  $app.querySelectorAll("[data-tex-set]").forEach((b) => b.onclick = () => {
    TEX.set(b.dataset.texSet);
    $app.querySelectorAll("[data-tex-set]").forEach((x) => x.classList.toggle("on", x === b));
    const n = document.getElementById("texName"); if (n) n.textContent = b.textContent;
  });
  // one group open at a time
  const gs = [...$app.querySelectorAll(".tgroup")];
  gs.forEach((g) => g.addEventListener("toggle", () => { if (g.open) gs.forEach((o) => { if (o !== g) o.open = false; }); }));
}
const MOON = '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"><path d="M20 14.5A8 8 0 0 1 9.5 4 8 8 0 1 0 20 14.5Z"/></svg>';
function themeFab() { return `<button class="theme-fab" id="themeFab" aria-label="Change theme (now ${themePref()})" title="Theme">${MOON}</button>`; }
function bindThemeFab() {
  const fab = document.getElementById("themeFab");
  if (fab) fab.onclick = () => {
    const ids = THEMES.map((t) => t[0]), next = ids[(ids.indexOf(themePref()) + 1) % ids.length];
    setTheme(next); fab.setAttribute("aria-label", `Change theme (now ${next})`);
    toast("Theme: " + THEMES.find((t) => t[0] === next)[1]);
  };
}

/* ---------- tiny helpers ---------- */
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const initials = (n) => (n || "?").trim().split(/\s+/).map((w) => w[0]).slice(0, 2).join("").toUpperCase();
const uid = () => Math.random().toString(36).slice(2, 10);
const hex = (n) => Array.from(crypto.getRandomValues(new Uint8Array(n)), (b) => b.toString(16).padStart(2, "0")).join("");
const DAY = 864e5;
function toast(msg) {
  const t = document.getElementById("toast");
  t.textContent = msg; t.classList.add("show");
  clearTimeout(toast._t); toast._t = setTimeout(() => t.classList.remove("show"), 2600);
}
function fmt(b) { if (!b) return "0 GB"; if (b >= 1e12) return (b / 1e12).toFixed(1) + " TB"; if (b >= 1e9) return (b / 1e9).toFixed(b >= 10e9 ? 0 : 1) + " GB"; if (b >= 1e6) return (b / 1e6).toFixed(b >= 10e6 ? 0 : 1) + " MB"; return Math.max(1, Math.round(b / 1e3)) + " KB"; }
function ago(t) {
  const s = (Date.now() - t) / 1000;
  if (s < 10) return "just now"; if (s < 60) return Math.floor(s) + " s ago"; if (s < 3600) return Math.floor(s / 60) + " min ago";
  if (s < 86400) return Math.floor(s / 3600) + " h ago"; if (s < 2 * 86400) return "yesterday";
  return new Date(t).toLocaleDateString("en-IN", { day: "numeric", month: "short" });
}
// tiny demo amounts (a few paise) would all read ₹0.00, so show 4 decimals below ₹1
const rupees = (paise) => { const r = paise / 100, d = r > 0 && r < 1 ? 4 : 2; return "₹" + r.toLocaleString("en-IN", { minimumFractionDigits: d, maximumFractionDigits: d }); };
function copy(text, msg) {
  (navigator.clipboard ? navigator.clipboard.writeText(text) : Promise.reject()).then(() => toast(msg), () => toast("Couldn't copy. Select the text instead."));
}
function saveBlob(blob, name) {
  const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = name;
  document.body.appendChild(a); a.click(); setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
}
function newCode() { return String(Math.floor(100000 + Math.random() * 900000)); }
const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;
function onKeyActivate(el, fn) { el.onclick = fn; el.onkeydown = (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); fn(); } }; }

/* ---------- icons ---------- */
const svg = (d, w = 20, sw = 1.8) => `<svg width="${w}" height="${w}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="${sw}" stroke-linecap="round" stroke-linejoin="round">${d}</svg>`;
const I = {
  chev: svg('<path d="m9 6 6 6-6 6"/>', 18, 2),
  back: svg('<path d="m15 6-6 6 6 6"/>', 18, 2),
  mail: svg('<rect x="3" y="5" width="18" height="14" rx="2"/><path d="m3 7 9 6 9-6"/>', 22),
  disk: svg('<ellipse cx="12" cy="6" rx="8" ry="3"/><path d="M4 6v6c0 1.7 3.6 3 8 3s8-1.3 8-3V6M4 12v6c0 1.7 3.6 3 8 3s8-1.3 8-3v-6"/>'),
  shield: svg('<path d="M12 3 5 6v5c0 4.5 3 8.3 7 10 4-1.7 7-5.5 7-10V6l-7-3Z"/><path d="m9 12 2 2 4-4"/>'),
  person: svg('<circle cx="12" cy="8" r="4"/><path d="M4 21c1.5-4 4.5-6 8-6s6.5 2 8 6"/>'),
  home: svg('<path d="M4 11 12 4l8 7v8a1 1 0 0 1-1 1h-4v-6H9v6H5a1 1 0 0 1-1-1v-8Z"/>'),
  clock: svg('<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>'),
  coin: svg('<path d="M4 7a2 2 0 0 1 2-2h12v4"/><rect x="3" y="7" width="18" height="13" rx="2"/><path d="M16 13.5h2"/>'),
  bell: svg('<path d="M6 9a6 6 0 1 1 12 0c0 6 2.5 7.5 2.5 7.5h-17S6 15 6 9Z"/><path d="M10 20a2 2 0 0 0 4 0"/>'),
  lock: svg('<rect x="5" y="10" width="14" height="10" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3"/>'),
  key: svg('<circle cx="8" cy="15" r="4"/><path d="m11 12 9-9m-4 4 3 3"/>'),
  laptop: svg('<rect x="4" y="5" width="16" height="11" rx="1.5"/><path d="M2 19h20"/>'),
  desktop: svg('<rect x="3" y="4" width="18" height="12" rx="1.5"/><path d="M8 20h8M12 16v4"/>'),
  phone: svg('<rect x="7" y="3" width="10" height="18" rx="2"/><path d="M11 18h2"/>'),
  help: svg('<circle cx="12" cy="12" r="9"/><path d="M9.5 9.5a2.5 2.5 0 1 1 3.5 2.3c-.7.3-1 .9-1 1.7M12 17h.01"/>'),
  trash: svg('<path d="M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3"/>', 18, 2),
  x: svg('<path d="M6 6l12 12M18 6 6 18"/>', 16, 2.2),
  finger: svg('<path d="M12 11v3a8 8 0 0 1-1.5 4.7M8 9.5a4 4 0 0 1 8 0v3.5a12 12 0 0 1-.8 4.3M5 13V9.5a7 7 0 0 1 12-4.9M19 9.5V12"/>', 22, 1.7),
  wifi: svg('<path d="M2 9a15 15 0 0 1 20 0M5 12.5a10 10 0 0 1 14 0M8.5 16a5 5 0 0 1 7 0"/><circle cx="12" cy="19" r="1"/>'),
  bolt: svg('<path d="M13 2 4 14h7l-1 8 9-12h-7l1-8Z"/>'),
  power: svg('<path d="M12 3v9M6.3 6.3a8 8 0 1 0 11.4 0"/>'),
  folder: svg('<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7Z"/>'),
  box: svg('<path d="m12 3 8 4.5v9L12 21l-8-4.5v-9L12 3Z"/><path d="m4 7.5 8 4.5 8-4.5M12 12v9"/>', 18),
  out: svg('<path d="M15 4h3a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-3M10 17l5-5-5-5M15 12H3"/>'),
  bank: svg('<path d="M3 10 12 4l9 6M5 10v8M9.5 10v8M14.5 10v8M19 10v8M3 21h18"/>'),
  spark: svg('<path d="M12 3v4M12 17v4M3 12h4M17 12h4M5.6 5.6l2.8 2.8M15.6 15.6l2.8 2.8M5.6 18.4l2.8-2.8M15.6 8.4l2.8-2.8"/>'),
  doc: svg('<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8l-5-5Z"/><path d="M14 3v5h5M9 13h6M9 17h4"/>', 18, 2),
  building: svg('<rect x="4" y="3" width="11" height="18" rx="1.5"/><path d="M15 9h4.5a.5.5 0 0 1 .5.5V21M8 7h3M8 11h3M8 15h3M3 21h18"/>'),
  down: svg('<path d="M12 4v12m0 0-5-5m5 5 5-5M5 20h14"/>', 18, 2),
  flask: svg('<path d="M9 3h6M10 3v6L4.5 18.5A1.7 1.7 0 0 0 6 21h12a1.7 1.7 0 0 0 1.5-2.5L14 9V3"/><path d="M7 15h10"/>'),
  pause: '<svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor"><rect x="6" y="5" width="4" height="14" rx="1"/><rect x="14" y="5" width="4" height="14" rx="1"/></svg>',
  play: '<svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor"><path d="M7 5v14l12-7z"/></svg>',
};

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
  el.querySelector(".g-x").onclick = (e) => { e.stopPropagation(); close(); };
  el.onclick = () => { close(); openNotifs(); };
  stack.prepend(el);
  while (stack.children.length > 3) stack.lastChild.remove();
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
function openNotifs() {
  const list = () => S.notifs.length ? S.notifs.map((n) => `
    <div class="li ${n.read ? "" : "unread"}"><span class="g-ico ${n.k}">${{ ok: "✓", acc: "↻", warn: "!", info: "i" }[n.k] || "•"}</span>
    <div style="flex:1;min-width:0"><b style="font-weight:600">${esc(n.t)}</b><div class="muted" style="font-size:13.5px">${esc(n.b)}</div><div class="t muted" style="font-size:12px">${ago(n.at)}</div></div></div>`).join("")
    : `<div class="empty">You're all caught up.</div>`;
  sheet("Notifications", `<div class="list" id="nl">${list()}</div>
    <div style="display:flex;gap:10px;margin-top:14px"><button class="btn ghost sm" id="nclear">Clear all</button></div>`, (b) => {
    S.notifs.forEach((n) => n.read = true); save(); updateBells();
    b.querySelector("#nclear").onclick = () => { S.notifs = []; save(); b.querySelector("#nl").innerHTML = list(); };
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
  if (!(S.stage === "done" && S.cfg && S.cfg.lockOn)) return;
  if (document.hidden) hiddenAt = Date.now();
  else if (hiddenAt && Date.now() - hiddenAt >= S.cfg.lockAfter * 1000) { locked = true; render(); }
});
function lockScreen() {
  return `<div class="onb lock"><div class="onb-card enter" style="max-width:360px;text-align:center">
    <div class="lock-ic">${I.lock}</div>
    <h1 id="main" tabindex="-1" style="font-size:26px">Echidna’s Source is locked</h1>
    <p class="lede" style="margin-bottom:18px">Enter your 4-digit PIN. Hosting keeps running while locked.</p>
    <div class="pin-dots" id="dots">${"<i></i>".repeat(4)}</div>
    <div class="pin-pad">${[1, 2, 3, 4, 5, 6, 7, 8, 9, "", 0, "del"].map((k) =>
      k === "" ? `<span aria-hidden="true"></span>`
        : k === "del" ? `<button data-k="del" aria-label="Delete">⌫</button>` : `<button data-k="${k}">${k}</button>`).join("")}</div>
    <p class="muted" id="lockmsg" style="font-size:13px;min-height:20px"></p>
    <button class="linkbtn" id="forgotPin" style="margin-top:4px">Forgot PIN?</button>
  </div></div>`;
}
/* No email in this app, so a forgotten PIN can't be reset by a code. The way in is resetting this app: the host
   itself (the agent, its pieces and its identity) is untouched, and the welcome screen offers "Carry on as …". */
function forgotPinScreen() {
  return `<div class="onb lock"><div class="onb-card enter" style="max-width:420px">
    <button class="back" id="pinBack">${I.back} Back</button>
    <h1 style="font-size:26px">Forgot your PIN?</h1>
    <p class="lede" style="margin-bottom:16px">Without the PIN, the way in is to reset this app. Hosting keeps running: this device stays a host with all its pieces, and you pick it up again with “Carry on as ${esc((S.dev && S.dev.name) || "this host")}”. Only this app's own settings are cleared.</p>
    <button class="btn danger-btn" id="pinWipe" style="width:100%">Reset this app</button>
  </div></div>`;
}
function bindOtp(boxes) {
  boxes[0].focus();
  boxes.forEach((b, i) => {
    b.oninput = () => { b.value = b.value.replace(/\D/g, ""); if (b.value && boxes[i + 1]) boxes[i + 1].focus(); };
    b.onkeydown = (e) => { if (e.key === "Backspace" && !b.value && boxes[i - 1]) boxes[i - 1].focus(); };
    b.onpaste = (e) => {
      const t = (e.clipboardData.getData("text") || "").replace(/\D/g, "").slice(0, boxes.length);
      if (t.length) { e.preventDefault(); t.split("").forEach((c, j) => boxes[j] && (boxes[j].value = c)); boxes[Math.min(t.length, boxes.length - 1)].focus(); }
    };
  });
}
function bindForgot() {
  document.getElementById("pinBack").onclick = () => { S.pinReset = false; render(); };
  document.getElementById("pinWipe").onclick = () => confirmBox("Reset this app?", "Your PIN, theme and notification choices are cleared. Hosting and your pieces stay as they are.", "Reset", () => {
    if (typeof LV !== "undefined" && LV.timer) { clearInterval(LV.timer); LV.timer = null; }
    wipe();
  });
}
function bindLock() {
  let pin = "";
  const dots = [...document.querySelectorAll("#dots i")], msg = document.getElementById("lockmsg");
  const paint = () => dots.forEach((d, i) => d.classList.toggle("on", i < pin.length));
  const press = async (k) => {
    if (k === "fp") { msg.textContent = "Fingerprint unlock arrives with the device plugin. Use your PIN for now."; return; }
    if (k === "del") pin = pin.slice(0, -1); else if (pin.length < 4) pin += k;
    paint();
    if (pin.length === 4) {
      if ((await hashPin(pin)) === S.cfg.pinHash) { locked = false; render(); }
      else { document.getElementById("dots").classList.add("shake"); msg.textContent = "Wrong PIN"; setTimeout(() => { pin = ""; paint(); document.getElementById("dots").classList.remove("shake"); }, 450); }
    }
  };
  document.querySelectorAll(".pin-pad button").forEach((b) => b.onclick = () => press(b.dataset.k));
  document.getElementById("forgotPin").onclick = () => { S.pinReset = true; render(); };
  document.onkeydown = (e) => { if (!locked) return; if (/^\d$/.test(e.key)) press(e.key); if (e.key === "Backspace") press("del"); };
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
  onBind && onBind(wrap.querySelector(".sheet-b"), close);
  a11yPass(wrap);
  return close;
}
function confirmBox(title, body, okLabel, onOk) {
  sheet(title, `<p style="margin:0 0 16px">${esc(body)}</p><div style="display:flex;gap:10px;justify-content:flex-end"><button class="btn ghost sm" id="cno">Cancel</button><button class="btn sm danger-btn" id="cyes">${esc(okLabel)}</button></div>`, (b, close) => {
    b.querySelector("#cno").onclick = close;
    b.querySelector("#cyes").onclick = () => { close(); onOk(); };
  });
}

/* ---------- recovery kit ---------- */
const WORDS = "amber anchor apple arrow aster autumn bamboo banyan beacon berry birch blossom breeze brook canyon cedar cherry cinder clover coral cotton crystal dawn delta desert dune echo ember fable falcon feather fern field flint forest frost garden ginger glacier harbor hazel heron honey horizon indigo iris island ivory jasmine juniper kettle kiwi lagoon lantern lemon lily lotus maple meadow mango marble meteor mint monsoon moss nectar needle oak ocean olive orbit orchid otter palm pebble pepper pine planet plum pond poppy prism quartz quill rain raven reed river robin saffron sage sail sand shadow silver sky slate spark spruce star stone storm summit sun swan thistle thunder tide tulip valley velvet violet walnut willow winter".split(" ");
function openRecovery() {
  const pick = () => Array.from(crypto.getRandomValues(new Uint32Array(12)), (n) => WORDS[n % WORDS.length]);
  const words = S.cfg.recoveryWords || pick();
  sheet("Recovery kit", `
    <p class="muted" style="margin:0 0 12px;font-size:14px">If you lose this device or forget your password, these 12 words get your host account back. Write them down and keep them offline.</p>
    <ol class="words">${words.map((w) => `<li>${w}</li>`).join("")}</ol>
    <div class="note" style="margin:12px 0"><span>🧪</span><span><b>Prototype:</b> the words aren't linked to your host identity yet.</span></div>
    <div style="display:flex;gap:10px;flex-wrap:wrap">
      <button class="btn sm" id="rcopy">Copy words</button>
      <button class="btn ghost sm" id="rsave">Save as text file</button>
      <button class="btn ghost sm" id="rdone">I've saved them</button>
    </div>`, (b, close) => {
    const txt = "Echidna’s Source recovery kit\n" + S.data.email + "\n\n" + words.map((w, i) => `${i + 1}. ${w}`).join("\n") + "\n\nKeep this offline.\n";
    b.querySelector("#rcopy").onclick = () => copy(words.join(" "), "Words copied");
    b.querySelector("#rsave").onclick = () => saveBlob(new Blob([txt], { type: "text/plain" }), "backslash-zero-host-recovery.txt");
    b.querySelector("#rdone").onclick = () => { S.cfg.recoveryWords = words; S.cfg.recoverySaved = true; save(); close(); refresh(); toast("Recovery kit marked as saved"); };
  });
}

/* ---------- re-render keeping scroll ---------- */
function refresh() {
  const main = document.querySelector(".main"), y = main ? main.scrollTop : 0;
  render();
  // a refresh shouldn't replay the entrance animations
  document.querySelectorAll("#app .stagger, #app .enter").forEach((el) => el.classList.remove("stagger", "enter"));
  const m = document.querySelector(".main"); if (m) m.scrollTop = y;
}

/* ---------- sliding glass tab indicator + finger drag (mobile only; hidden on desktop) ---------- */
let prevTab = -1, swallowClick = false;
function slideIndicator() {
  const ind = document.querySelector(".pill-ind"), tabs = [...document.querySelectorAll(".pill-tab")];
  if (!ind || !tabs.length) return;
  const idx = Math.max(0, PAGES.findIndex((p) => p.id === S.page));
  const x = (i) => tabs[i].offsetLeft - tabs[0].offsetLeft;
  const from = prevTab < 0 ? idx : prevTab;
  ind.style.transition = "none";
  ind.style.transform = `translateX(${x(from)}px)`;
  void ind.offsetWidth;
  ind.style.transition = "";
  ind.style.transform = `translateX(${x(idx)}px)`;
  if (from !== idx) { ind.classList.remove("squish"); void ind.offsetWidth; ind.classList.add("squish"); }
  prevTab = idx;
}
function bindPillDrag() {
  const pills = document.querySelector(".pills"), ind = document.querySelector(".pill-ind");
  if (!pills || !ind) return;
  const tabs = [...pills.querySelectorAll(".pill-tab")];
  const pos = tabs.map((t) => t.offsetLeft - tabs[0].offsetLeft), max = pos[pos.length - 1];
  const nearest = (x) => pos.reduce((best, p, i) => Math.abs(p - x) < Math.abs(pos[best] - x) ? i : best, 0);
  let start = null;
  pills.onpointerdown = (e) => {
    if (e.button > 0) return;
    start = { x: e.clientX, base: new DOMMatrix(getComputedStyle(ind).transform).m41, moved: false, id: e.pointerId };
    ind.classList.add("held");
  };
  pills.onpointermove = (e) => {
    if (!start || e.pointerId !== start.id) return;
    const dx = e.clientX - start.x;
    if (!start.moved && Math.abs(dx) < 6) return;
    if (!start.moved) { start.moved = true; ind.classList.add("drag"); try { pills.setPointerCapture(e.pointerId); } catch { /* capture is a nicety */ } }
    let x = start.base + dx;
    if (x < 0) x = x / 3; else if (x > max) x = max + (x - max) / 3;
    ind.style.transition = "none";
    ind.style.transform = `translateX(${x}px)`;
    const n = nearest(Math.min(max, Math.max(0, x)));
    tabs.forEach((t, i) => t.classList.toggle("on", i === n));
  };
  const end = (e) => {
    if (!start || e.pointerId !== start.id) return;
    ind.classList.remove("held", "drag");
    if (start.moved) {
      swallowClick = true; setTimeout(() => swallowClick = false, 50);
      const x = new DOMMatrix(getComputedStyle(ind).transform).m41, n = nearest(Math.min(max, Math.max(0, x)));
      ind.style.transition = "";
      ind.style.transform = `translateX(${pos[n]}px)`;
      if (PAGES[n].id !== S.page) {
        prevTab = n;
        setTimeout(() => { S.page = PAGES[n].id; save(); render(); document.querySelector(".main").scrollTop = 0; }, 260);
      }
    }
    start = null;
  };
  pills.onpointerup = end;
  pills.onpointercancel = end;
}
