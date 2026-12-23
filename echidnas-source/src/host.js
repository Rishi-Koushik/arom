/* Echidna’s Source: the host app (people who lend spare disk space to the AROM network).
   In the apps everything is real: the host agent on this device (link.js: Python on a laptop, built into the app on
   a phone) keeps the pieces and answers spot-checks, and the network's own numbers are shown. No billing for now.
   Opened in a plain browser (no agent), a small engine at the bottom simulates hosting with the project's rules
   (SUPREME-README §6 + CONTRACT §§6, 13), only so the screens can be looked at:
   - heartbeat every 3 s while on; audits only while on and scheduled on
   - first 10 passed checks = trial; reputation EMA (start 0.5, alpha 0.1); suspended below 0.2 or after 2 bad proofs
   - off during declared off-hours is never penalised; off during on-hours > 12 s = unexpected, > 12 sim h = pieces lost
   - demo clock 1 sim hour = 10 real seconds */

const S = loadState() || freshState();
function freshState() { return { stage: "welcome", mode: "new", data: {}, page: "home" }; }
function save() { try { localStorage.setItem(STORE_KEY, JSON.stringify(S)); } catch { /* storage may be blocked */ } }
function loadState() { try { return JSON.parse(localStorage.getItem(STORE_KEY)); } catch { return null; } }
function go(patch) { Object.assign(S, patch); save(); render(); }

/* ---------- rules (mirrors config.json in project1) ---------- */
const RULE = {
  auditsToPass: 10,         // vetting.audits_to_pass
  repStart: 0.5, alpha: 0.1, suspendBelow: 0.2, suspendAfterBad: 2,
  graceS: 12,               // liveness.grace_s (real seconds)
  lostAfterSimH: 12,        // liveness.lost_after_sim_h
  simHourS: 10,             // demo clock: speed 360
  beatS: 3,                 // liveness.heartbeat_interval_s
};

/* ---------- schedules: 168 slots (Mon 00:00 … Sun 23:00), presets from shared/presets.json ---------- */
const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const PRESETS = {
  always: { label: "Always on", sub: "24 h", days: [0, 1, 2, 3, 4, 5, 6], s: 0, e: 24 },
  morning: { label: "Morning shift", sub: "06:00–14:00", days: [0, 1, 2, 3, 4, 5, 6], s: 6, e: 14 },
  evening: { label: "Evening shift", sub: "14:00–22:00", days: [0, 1, 2, 3, 4, 5, 6], s: 14, e: 22 },
  night: { label: "Night shift", sub: "22:00–06:00", days: [0, 1, 2, 3, 4, 5, 6], s: 22, e: 6 },
  office: { label: "Office hours", sub: "Mon–Fri 09–18", days: [0, 1, 2, 3, 4], s: 9, e: 18 },
  student: { label: "Student laptop", sub: "17:00–01:00", days: [0, 1, 2, 3, 4, 5, 6], s: 17, e: 1 },
  lab: { label: "College lab", sub: "Mon–Sat 08–17", days: [0, 1, 2, 3, 4, 5], s: 8, e: 17 },
};
function gridFrom(days, s, e) {
  const g = Array(168).fill(0);
  for (const d of days) {
    const len = ((e - s + 24) % 24) || 24;
    for (let i = 0; i < len; i++) { const h = s + i; g[(((d + Math.floor(h / 24)) % 7) * 24) + (h % 24)] = 1; }
  }
  return g;
}
const presetGrid = (id) => { const p = PRESETS[id]; return gridFrom(p.days, p.s, p.e); };
const slotNow = () => { const n = new Date(); return ((n.getDay() + 6) % 7) * 24 + n.getHours(); };
const scheduledNow = () => !!(S.sched && S.sched.grid[slotNow()]);
const hoursPerWeek = (g) => g.reduce((a, b) => a + b, 0);
function hhmm(h) { return String(h % 24 === 0 && h ? 24 : h).padStart(2, "0") + ":00"; }
function dayRanges(g, d) {
  const out = []; let s = -1;
  for (let h = 0; h <= 24; h++) {
    const on = h < 24 && g[d * 24 + h];
    if (on && s < 0) s = h; if (!on && s >= 0) { out.push(`${hhmm(s)}–${hhmm(h)}`); s = -1; }
  }
  return out.join(", ");
}
function describeGrid(g) {
  if (hoursPerWeek(g) === 168) return "Every day, all day";
  if (!hoursPerWeek(g)) return "No hours set";
  const groups = [];
  for (let d = 0; d < 7; d++) {
    const r = dayRanges(g, d); if (!r) continue;
    const last = groups[groups.length - 1];
    if (last && last.r === r && last.days[last.days.length - 1] === d - 1) last.days.push(d); else groups.push({ r, days: [d] });
  }
  return groups.map(({ r, days }) => {
    const label = days.length === 7 ? "Every day" : days.length > 2 ? `${DAYS[days[0]]}–${DAYS[days[days.length - 1]]}` : days.map((d) => DAYS[d]).join(", ");
    return `${label} ${r}`;
  }).join(" · ");
}
/* when does the current on/off stretch end? returns hours from now (0..168) */
function nextChange() {
  const g = S.sched.grid, i0 = slotNow(), cur = g[i0];
  for (let k = 1; k <= 168; k++) if (g[(i0 + k) % 168] !== cur) return { at: k, on: !cur };
  return null;
}
function untilText() {
  const nc = nextChange(); if (!nc) return scheduledNow() ? "all week" : "never (no hours set)";
  const n = new Date(); n.setMinutes(0, 0, 0); n.setHours(n.getHours() + nc.at);
  const t = n.toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit", hour12: false });
  const day = nc.at < 24 - new Date().getHours() ? "" : " " + DAYS[(n.getDay() + 6) % 7];
  return `${nc.on ? "starts" : "until"} ${t}${day}`;
}

/* Plain words → hours. A small local reader; the AI availability module (11) will replace it. */
function parseWords(txt) {
  const t = " " + txt.toLowerCase().replace(/[–—]/g, "-") + " ";
  let days = [0, 1, 2, 3, 4, 5, 6];
  if (/weekday|week day|mon(day)?\s*-\s*fri|monday to friday|working day/.test(t)) days = [0, 1, 2, 3, 4];
  else if (/weekend/.test(t)) days = [5, 6];
  else if (/mon(day)?\s*-\s*sat|except sunday/.test(t)) days = [0, 1, 2, 3, 4, 5];
  const toH = (n, ap) => { let h = +n % 12; if (ap === "pm") h += 12; if (!ap && +n === 24) h = 0; else if (!ap) h = +n; return h % 24; };
  let m = t.match(/(\d{1,2})(?::\d{2})?\s*(am|pm)?\s*(?:-|to|till|until)\s*(\d{1,2})(?::\d{2})?\s*(am|pm)?/);
  let s, e;
  if (m) {
    let ap1 = m[2], ap2 = m[4];
    if (!ap1 && ap2) ap1 = +m[1] > +m[3] && ap2 === "am" ? "pm" : ap2; // "9 to 5pm"
    s = toH(m[1], ap1); e = toH(m[3], ap2);
    if (!m[2] && !m[4] && +m[1] < 12 && +m[3] <= 12 && +m[3] < +m[1]) e = +m[3] + 12; // "9 to 5"
  } else if (/all day|always|24\s*(h|hours)|whole day/.test(t)) { s = 0; e = 24; }
  else if (/night/.test(t)) { s = 22; e = 6; }
  else if (/evening/.test(t)) { s = 17; e = 23; }
  else if (/afternoon/.test(t)) { s = 12; e = 17; }
  else if (/morning/.test(t)) { s = 6; e = 12; }
  else if (/office|work hours|college|class/.test(t)) { s = 9; e = 17; }
  else return null;
  if (s === e) e = s + 24;
  return gridFrom(days, s, e === 24 ? 0 : e);
}

/* ---------- drives (real in the desktop app, sample in a browser) ---------- */
let DRIVES = [{ root: "C:\\", free: 118e9, total: 475e9, sample: true }, { root: "D:\\", free: 412e9, total: 931e9, sample: true }];
async function loadDrives() {
  if (typeof PHONE !== "undefined" && PHONE) {
    try { const sp = JSON.parse(EchidnaHost.space()); DRIVES = [{ root: "Phone", free: sp.free, total: sp.total }]; } catch { /* keep the sample */ }
    if (S.stage !== "done") render();
    return;
  }
  if (!tauri) return;
  const found = [];
  for (const L of "CDEFGH") {
    try { const [free, total] = await tauri.invoke("disk_space", { path: L + ":\\" }); if (total > 0) found.push({ root: L + ":\\", free, total }); } catch { /* no such drive */ }
  }
  if (found.length) { DRIVES = found; if (S.stage !== "done") render(); }
}
const driveOf = (folder) => DRIVES.find((d) => folder && folder.toUpperCase().startsWith(d.root.toUpperCase())) || DRIVES[DRIVES.length - 1];
const maxOffer = (folder) => Math.max(PHONE ? 1e9 : 5e9, Math.floor(driveOf(folder).free * 0.9 / 1e9) * 1e9);
const minOffer = () => (PHONE ? 1 : 5); // GB
/* Where a new host keeps its pieces: <drive with the most free space>\EchidnasSource. */
const defaultFolder = () => (PHONE ? "Phone" : DRIVES.slice().sort((a, b) => b.free - a.free)[0].root + "EchidnasSource");

/* ---------- account defaults ---------- */
function defaults() {
  S.cfg = Object.assign({ lockOn: false, pinHash: "", lockAfter: 60, osNotif: false, wifiOnly: false, chargerOnly: false, boot: false,
    nFail: true, nPiece: true, nHours: true }, S.cfg || {});
  S.notifs = S.notifs || [];
  S.emailPrefs = Object.assign(defaultEmailPrefs(), { news: false }, S.emailPrefs || {});
  S.host = Object.assign({ id: "prov_" + hex(4), joined: Date.now(), state: "vetting", paused: false, ok: 0, fail: 0, bad: 0, rep: RULE.repStart,
    pieces: [], activity: [], lastBeat: 0, offSince: 0, failNext: false }, S.host || {});
}
const H = () => S.host;
// real numbers (agent /health) whenever linked or in the desktop app; the browser demo simulates
const liveMode = () => !!(S.link || tauri);
const usedBytes = () => liveMode() ? (H().liveUsed || 0) : H().pieces.reduce((a, p) => a + p.size, 0);
const offerBytes = () => liveMode() && H().liveCap ? H().liveCap : S.dev.offer;
const pieceCount = () => liveMode() ? (H().liveReplicas || 0) : H().pieces.length;
function log(t, k = "") { H().activity.unshift({ t, k, at: Date.now() }); H().activity = H().activity.slice(0, 60); }
const dayKey = (t = Date.now()) => { const d = new Date(t); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`; };

/* ---------- live status ---------- */
let battery = null;
if (navigator.getBattery) navigator.getBattery().then((b) => { battery = b; b.onchargingchange = () => { tickEngine(); paintLive(); }; }).catch(() => {});
function conditionsMet() {
  if (S.cfg.chargerOnly && battery && !battery.charging) return "Waiting for the charger";
  if (S.cfg.wifiOnly && !navigator.onLine) return "Waiting for Wi-Fi";
  if (!navigator.onLine) return "No network";
  return "";
}
function status() {
  const h = H();
  // desktop app (or linked): the agent's /health decides (link.js)
  if (tauri && !S.link && h.state !== "left" && !LV.health && !LV.auto && !LV.autoErr && !LV.identAgent && LV.at)
    return { key: "offline", title: "Not hosting yet", sub: "Nothing is stored on this device. Start hosting in Account → Host agent.", tone: "off" };
  if (S.link || tauri) return linkStatus();
  if (h.state === "left") return { key: "left", title: "You've left the network", sub: "No pieces are stored here any more.", tone: "off" };
  if (h.state === "suspended") return { key: "susp", title: "Hosting is suspended", sub: "Spot-checks found pieces that were changed or missing.", tone: "bad" };
  const sched = scheduledNow(), cond = conditionsMet();
  if (h.paused) return sched
    ? { key: "paused", title: "Paused during your hours", sub: offlineText(), tone: "bad" }
    : { key: "paused", title: "Paused", sub: `Outside your hours anyway · hosting ${untilText()}`, tone: "off" };
  if (!sched) return { key: "off", title: "Off, as scheduled", sub: `Hosting ${untilText()} · no penalty while off`, tone: "off" };
  if (cond) return { key: "wait", title: cond, sub: offlineText(), tone: "bad" };
  return { key: "on", title: "Hosting", sub: `On ${untilText()} · last heartbeat ${h.lastBeat ? Math.max(0, Math.round((Date.now() - h.lastBeat) / 1000)) + " s ago" : "—"}`, tone: "on" };
}
function offlineText() {
  const h = H(); if (!h.offSince) return "Counts as off during your hours.";
  const s = (Date.now() - h.offSince) / 1000, lostS = RULE.lostAfterSimH * RULE.simHourS;
  if (s < RULE.graceS) return `Counts as off during your hours in ${Math.ceil(RULE.graceS - s)} s.`;
  return h.pieces.length ? `Unexpectedly off. Pieces move to other hosts in ${Math.max(0, Math.ceil(lostS - s))} s (12 demo hours).` : "Unexpectedly off during your hours.";
}
const isOnline = () => status().key === "on";

/* ---------- screens ---------- */
const PAGES = [
  { id: "home", label: "Home", icon: I.home },
  { id: "space", label: "Space", icon: I.disk },
  { id: "hours", label: "Hours", icon: I.clock },
  { id: "account", label: "Account", icon: I.person },
];
function render() {
  if (S.stage === "verify") S.stage = "device"; // older versions had an email-code step
  const views = { welcome, account: accountForm, device: deviceStep, hours: hoursStep, agree: agreeStep, done: hostApp };
  const view = views[S.stage] || welcome;
  $app.innerHTML = view() + (S.stage !== "done" ? themeFab() : "");
  bindThemeFab();
  (BIND[S.stage] || (() => {}))();
  bindLegalLinks($app);
  a11yPass($app);
  showConsentBanner();
}
const STEPS = 4;
function steps(n) { return `<div class="steps" aria-label="Step ${n} of ${STEPS}">${Array.from({ length: STEPS }, (_, i) => `<i class="${i < n ? "on" : ""}"></i>`).join("")}</div>`; }
const brand = `<div class="brand"><div class="logo"><img src="logo.png" alt=""></div><div><b>Echidna’s Source</b><span>Lend spare space, keep files safe</span></div></div>`;

/* A host already set up on this device (a laptop folder, or the phone's built-in agent): offer to carry on with it. */
let FOUND = null; // { name, owner_name, provider_id, coordinator, capacity_bytes, schedule, folder }
async function findHost() {
  if (FOUND || !tauri) return;
  if (PHONE) { const id = phoneIdentity(); if (id) { FOUND = { ...id, folder: "Phone" }; render(); } return; }
  for (const d of DRIVES) {
    const folder = d.root + "EchidnasSource";
    const id = await tauri.invoke("agent_identity", { dataDir: folder }).catch(() => null);
    if (id) { FOUND = { ...id, folder }; if (S.stage === "welcome") render(); return; }
  }
}
function welcome() {
  return `<div class="onb"><div class="onb-card stagger">
    ${brand}
    <h1 id="main" tabindex="-1">Lend your spare disk space.</h1>
    <p class="lede">Keep locked pieces of other people's files on this ${PHONE ? "phone" : "device"} during the hours you choose. You can't open them, and nobody can see your own files. It works on any Wi-Fi${PHONE ? " or mobile data" : ""}: this device reaches the network over the internet.</p>
    <div class="list" style="margin-bottom:22px">
      <div class="li"><span class="row-ic">${I.disk}</span><div><b style="font-weight:600">You pick how much space</b><div class="muted" style="font-size:13.5px">${PHONE ? "From 1 GB" : "From 5 GB"} up to most of the free space. Change it any time.</div></div></div>
      <div class="li"><span class="row-ic">${I.clock}</span><div><b style="font-weight:600">You pick your hours</b><div class="muted" style="font-size:13.5px">Being off outside your hours is never held against you.</div></div></div>
      <div class="li"><span class="row-ic">${I.shield}</span><div><b style="font-weight:600">Checked, never opened</b><div class="muted" style="font-size:13.5px">Surprise spot-checks prove the pieces are still here and unchanged.</div></div></div>
    </div>
    <div style="display:grid;gap:10px">
      ${FOUND ? `<button class="btn" data-found>Carry on as ${esc(FOUND.name || "this host")}</button>
      <p class="muted" style="font-size:13px;margin:-2px 0 4px">This ${PHONE ? "phone" : "device"} already hosts${FOUND.folder && !PHONE ? ` (${esc(FOUND.folder)})` : ""}. Its pieces and spot-check record stay as they are.</p>
      <button class="btn ghost" data-mode="new">Set up a new host instead</button>` : `<button class="btn" data-mode="new">Become a host</button>`}
    </div>
    ${legalFooter()}
  </div></div>`;
}
function accountForm() {
  const d = S.data;
  return `<div class="onb"><div class="onb-card enter">
    <button class="back" data-back="welcome">${I.back} Back</button>
    ${steps(1)}
    <h1 id="main" tabindex="-1">About you</h1>
    <p class="lede">Your name is only shown to the network as the owner of this device. A nickname is fine. No email, no password: the network knows this device by its own key.</p>
    <form id="f" novalidate>
      <div class="field"><label for="name">Your name or nickname</label><input id="name" required value="${esc(d.name)}" autocomplete="nickname" maxlength="40"></div>
      <label class="check"><input type="checkbox" id="terms" ${d.consents ? "checked" : ""}> <span>I'm 18 or older, I agree to the <button type="button" class="linkbtn" data-legal="terms">Terms of service</button> and I've read the <button type="button" class="linkbtn" data-legal="privacy">Privacy policy</button>.</span></label>
      <div class="field err" id="err" hidden></div>
      <button class="btn" type="submit">Continue</button>
    </form>
  </div></div>`;
}
function deviceStep() {
  const dv = S.dev || (S.dev = { name: defaultDeviceName(), type: PHONE || /Android|iPhone/i.test(navigator.userAgent) ? "phone" : "laptop", folder: defaultFolder(), offer: PHONE ? 2e9 : 50e9 });
  if (PHONE) { dv.type = "phone"; dv.folder = "Phone"; }
  const mx = maxOffer(dv.folder);
  if (dv.offer > mx) dv.offer = mx;
  return `<div class="onb"><div class="onb-card enter" style="max-width:560px">
    <button class="back" data-back="account">${I.back} Back</button>
    ${steps(2)}
    <h1 id="main" tabindex="-1">Set up this ${PHONE ? "phone" : "device"}</h1>
    <p class="lede">${PHONE ? "Other people's locked pieces are kept in this app's own storage on the phone." : "Other people's locked pieces will be kept in one folder on this device."}</p>
    <form id="f" novalidate>
      <div class="field"><label for="dname">Device name</label><input id="dname" value="${esc(dv.name)}" maxlength="40"><span class="hint">Shown to the network. Don't use your real name.</span></div>
      ${PHONE ? "" : `<div class="field"><label>Device type</label>
        <div class="chips tight">${[["laptop", "Laptop"], ["desktop", "Desktop"]].map(([v, l]) => `<button type="button" class="chip ${dv.type === v ? "on" : ""}" data-type="${v}">${l}</button>`).join("")}</div></div>
      ${driveField(dv)}`}
      ${offerField(dv, mx)}
      <div class="field err" id="err" hidden></div>
      <button class="btn" type="submit">Continue</button>
    </form>
  </div></div>`;
}
function driveField(dv) {
  return `<div class="field"><label>Drive</label>
      <div class="drives">${DRIVES.map((d) => `<button type="button" class="drive ${driveOf(dv.folder) === d ? "on" : ""}" data-drive="${esc(d.root)}">
        <b>${esc(d.root)}</b><span>${fmt(d.free)} free of ${fmt(d.total)}</span><i style="width:${(100 - d.free / d.total * 100).toFixed(1)}%"></i></button>`).join("")}</div>
      ${DRIVES[0].sample ? `<span class="hint">🧪 Sample drives in the browser. The desktop app reads your real drives.</span>` : ""}</div>
    <div class="field"><label for="folder">Folder</label><input id="folder" value="${esc(dv.folder)}" spellcheck="false"><span class="hint">Created if it doesn't exist. Don't delete or edit files inside it.</span></div>`;
}
function offerField(dv, mx) {
  return `<div class="field"><label for="offer">Space to offer · <b id="offerv">${fmt(dv.offer)}</b></label>
      <input type="range" id="offer" min="${minOffer()}" max="${Math.round(mx / 1e9)}" step="1" value="${Math.round(dv.offer / 1e9)}">
      <span class="hint" id="offerh">Up to ${fmt(mx)} ${PHONE ? "on this phone" : "on this drive"} · only what's actually kept is used</span></div>`;
}
function defaultDeviceName() {
  const ua = navigator.userAgent;
  return /Android/i.test(ua) ? "My-Android-Phone" : /Windows/i.test(ua) ? "My-Windows-PC" : /Mac/i.test(ua) ? "My-Mac" : "My-Device";
}

/* ---------- hours: shared editor (onboarding + Hours page) ---------- */
let draft = null; // { mode, preset, grid, words }
function hoursEditor() {
  const g = draft.grid;
  return `<div class="seg hours-mode" role="tablist">${[["preset", "Pick a preset"], ["custom", "Paint your week"], ["words", "Say it in words"]].map(([m, l]) =>
      `<button type="button" role="tab" class="${draft.mode === m ? "on" : ""}" data-hmode="${m}" aria-selected="${draft.mode === m}">${l}</button>`).join("")}</div>
    ${draft.mode === "preset" ? `<div class="presets">${Object.entries(PRESETS).map(([id, p]) => `
      <button type="button" class="preset ${draft.preset === id ? "on" : ""}" data-preset="${id}"><b>${p.label}</b><span>${p.sub}</span></button>`).join("")}</div>` : ""}
    ${draft.mode === "words" ? `<div class="field" style="margin-bottom:12px"><label for="hw">When is this device usually on?</label>
      <div class="words-row"><input id="hw" value="${esc(draft.words || "")}" placeholder="e.g. weekdays 6pm to 11pm, or nights"><button type="button" class="btn sm" id="hwgo">Read it</button></div>
      <span class="hint" id="hwhint">Try “evenings”, “weekends all day”, “9 to 5 weekdays”. 🧪 A simple local reader for now; the AI module takes over later.</span></div>` : ""}
    ${draft.mode === "custom" ? `<p class="muted" style="font-size:13.5px;margin:0 0 10px">Click or drag across the grid to switch hours on and off.</p>` : ""}
    ${draft.mode === "custom" ? `<p class="sr-only" id="wgHelp">Use the arrow keys to move between hours and Space to switch an hour on or off.</p>` : ""}
    <div class="wgrid ${draft.mode === "custom" ? "edit" : ""}" id="wgrid" role="group" aria-label="Weekly hours${draft.mode === "custom" ? "" : ": " + esc(describeGrid(g))}" ${draft.mode === "custom" ? 'aria-describedby="wgHelp"' : ""}>
      <span aria-hidden="true"></span>${Array.from({ length: 24 }, (_, h) => `<span class="hh" aria-hidden="true">${h % 6 === 0 ? String(h).padStart(2, "0") : ""}</span>`).join("")}
      ${DAYS.map((d, di) => `<span class="dd" aria-hidden="true">${d}</span>${Array.from({ length: 24 }, (_, h) => { const i = di * 24 + h; return draft.mode === "custom"
        ? `<i data-slot="${i}" role="checkbox" aria-checked="${!!g[i]}" aria-label="${d} ${hhmm(h)}" tabindex="${i === (draft.focus ?? slotNow()) ? 0 : -1}" class="${g[i] ? "on" : ""}${i === slotNow() ? " now" : ""}"></i>`
        : `<i aria-hidden="true" class="${g[i] ? "on" : ""}${i === slotNow() ? " now" : ""}"></i>`; }).join("")}`).join("")}
    </div>
    <div class="hours-sum"><b id="hsum">${hoursPerWeek(g)} h a week</b><span class="muted" id="hdesc">${esc(describeGrid(g))}</span></div>`;
}
function bindHoursEditor(onChange) {
  const box = document.getElementById("hoursbox");
  const redraw = () => { box.innerHTML = hoursEditor(); bindHoursEditor(onChange); };
  const paintSum = () => { document.getElementById("hsum").textContent = hoursPerWeek(draft.grid) + " h a week"; document.getElementById("hdesc").textContent = describeGrid(draft.grid); onChange && onChange(); };
  box.querySelectorAll("[data-hmode]").forEach((b) => b.onclick = () => { draft.mode = b.dataset.hmode; redraw(); });
  box.querySelectorAll("[data-preset]").forEach((b) => b.onclick = () => { draft.preset = b.dataset.preset; draft.grid = presetGrid(draft.preset); redraw(); onChange && onChange(); });
  const hw = document.getElementById("hwgo");
  if (hw) {
    const inp = document.getElementById("hw");
    const read = () => {
      draft.words = inp.value;
      const g = parseWords(inp.value);
      if (!g) { document.getElementById("hwhint").textContent = "Couldn't read that. Try a time range like “6pm to 11pm”, or “nights”."; return; }
      draft.grid = g; draft.preset = null; redraw(); onChange && onChange(); toast("Hours read. Check the grid below.");
    };
    hw.onclick = read; inp.onkeydown = (e) => { if (e.key === "Enter") { e.preventDefault(); read(); } };
  }
  const grid = document.getElementById("wgrid");
  if (draft.mode !== "custom") return;
  let painting = null;
  const cellAt = (e) => { const el = document.elementFromPoint(e.clientX, e.clientY); return el && el.dataset && el.dataset.slot != null && grid.contains(el) ? el : null; };
  const paint = (el) => { const i = +el.dataset.slot; if (draft.grid[i] !== painting) { draft.grid[i] = painting; el.classList.toggle("on", !!painting); el.setAttribute("aria-checked", !!painting); draft.preset = null; paintSum(); } };
  grid.onkeydown = (e) => {
    const el = e.target.closest("[data-slot]"); if (!el) return;
    let i = +el.dataset.slot;
    const move = { ArrowRight: 1, ArrowLeft: -1, ArrowDown: 24, ArrowUp: -24, Home: -(i % 24), End: 23 - (i % 24) }[e.key];
    if (move !== undefined) { e.preventDefault(); i = Math.min(167, Math.max(0, i + move)); const next = grid.querySelector(`[data-slot="${i}"]`); el.tabIndex = -1; next.tabIndex = 0; next.focus(); draft.focus = i; return; }
    if (e.key === " " || e.key === "Enter") { e.preventDefault(); painting = draft.grid[i] ? 0 : 1; paint(el); painting = null; }
  };
  grid.onpointerdown = (e) => { const el = cellAt(e); if (!el) return; e.preventDefault(); painting = draft.grid[+el.dataset.slot] ? 0 : 1; try { grid.setPointerCapture(e.pointerId); } catch { /* optional */ } paint(el); };
  grid.onpointermove = (e) => { if (painting == null) return; const el = cellAt(e); if (el) paint(el); };
  grid.onpointerup = grid.onpointercancel = () => { painting = null; };
}
function hoursStep() {
  if (!draft) draft = S.sched ? JSON.parse(JSON.stringify(S.sched)) : { mode: "preset", preset: "always", grid: presetGrid("always"), words: "" };
  return `<div class="onb"><div class="onb-card enter" style="max-width:720px">
    <button class="back" data-back="device">${I.back} Back</button>
    ${steps(3)}
    <h1 id="main" tabindex="-1">When is this ${PHONE ? "phone" : "device"} usually on?</h1>
    <p class="lede">New pieces go to hosts that are on when they're uploaded, so your hours decide when you're picked. Be honest: being off outside these hours is never held against you.</p>
    <div id="hoursbox">${hoursEditor()}</div>
    <div class="field err" id="err" hidden></div>
    <button class="btn" id="hnext" style="margin-top:18px;width:100%">Continue</button>
  </div></div>`;
}
function agreeStep() {
  const dv = S.dev, srv = localStorageGet("bz-server", LINK_DEFAULT_SERVER);
  return `<div class="onb"><div class="onb-card enter" style="max-width:560px">
    <button class="back" data-back="hours">${I.back} Back</button>
    ${steps(4)}
    <h1 id="main" tabindex="-1">Join the network</h1>
    <div class="list" style="margin:4px 0 18px">
      <div class="li"><span class="k">Device</span><span class="v">${esc(dv.name)} · ${esc(dv.type)}</span></div>
      <div class="li"><span class="k">Space</span><span class="v">${fmt(dv.offer)}${PHONE ? " in this app's storage" : ` in ${esc(dv.folder)}`}</span></div>
      <div class="li"><span class="k">Hours</span><span class="v">${esc(describeGrid(S.sched.grid))}</span></div>
    </div>
    <form id="jf" novalidate style="display:grid;gap:12px">
      <div class="field"><label for="jsrv">Network address</label><input id="jsrv" value="${esc(srv)}" autocapitalize="off" spellcheck="false" inputmode="url"><span class="hint">The network this ${PHONE ? "phone" : "device"} lends space to. It's reached over the internet, so any Wi-Fi${PHONE ? " or mobile data" : ""} works.</span></div>
      <div class="field"><label for="jkey">Network key</label><input id="jkey" type="password" autocomplete="off" spellcheck="false"><span class="hint">From the network's owner. Only needed the first time; it's handed to the host agent and never saved.</span></div>
      <div class="rules">
        <div><span>1</span><p><b>You keep locked pieces.</b> They're encrypted before they reach you. You can't open them, and their owners never see your files.</p></div>
        <div><span>2</span><p><b>Spot-checks happen by surprise.</b> If a piece is changed or deleted, the check fails and hosting can be suspended.</p></div>
        <div><span>3</span><p><b>Off outside your hours is fine.</b> Off during your hours for a long time (12 hours) and your pieces move to other hosts.</p></div>
        <div><span>4</span><p><b>First ${RULE.auditsToPass} passed checks are a trial.</b> After that you're a trusted host.</p></div>
      </div>
      <label class="agree"><input type="checkbox" id="ok"> <span>I understand and want to start hosting</span></label>
      <div class="field err" id="err" hidden></div>
      <p class="muted" id="jmsg" style="font-size:13px;margin:0" aria-live="polite"></p>
      <button class="btn" id="start" type="submit" disabled style="width:100%">Start hosting</button>
    </form>
  </div></div>`;
}

/* ---------- onboarding bindings ---------- */
const BIND = {
  welcome() {
    $app.querySelectorAll("[data-mode]").forEach((b) => b.onclick = () => go({ stage: "account", mode: b.dataset.mode }));
    const f = $app.querySelector("[data-found]");
    if (f) f.onclick = () => carryOn(FOUND);
    findHost();
  },
  account() {
    backBtn();
    const f = document.getElementById("f"), err = document.getElementById("err");
    f.onsubmit = (e) => {
      e.preventDefault();
      const name = (document.getElementById("name").value || "").trim();
      if (!name) return fieldError(err, "Enter a name or nickname.", "name");
      if (!document.getElementById("terms").checked) return fieldError(err, "Please confirm you're 18 or older and agree to the Terms of service.", "terms");
      go({ data: { name, consents: { terms: BUSINESS.updated, privacy: BUSINESS.updated, at: Date.now() } }, stage: "device" });
    };
  },
  device() {
    backBtn();
    const dv = S.dev;
    $app.querySelectorAll("[data-type]").forEach((b) => b.onclick = () => {
      dv.type = b.dataset.type;
      $app.querySelectorAll("[data-type]").forEach((x) => x.classList.toggle("on", x === b)); save();
    });
    bindDriveAndOffer(dv, () => { save(); render(); });
    // keep a typed name when a drive or folder choice redraws this screen
    document.getElementById("dname").oninput = (e) => { dv.name = e.target.value; save(); };
    document.getElementById("f").onsubmit = (e) => {
      e.preventDefault();
      const err = document.getElementById("err"), name = document.getElementById("dname").value.trim();
      const fail = (m) => { err.textContent = m; err.hidden = false; };
      if (!name) return fail("Give this device a name.");
      if (!PHONE) {
        const folder = document.getElementById("folder").value.trim();
        if (!/^[A-Za-z]:\\/.test(folder)) return fail("Enter a full folder path, like D:\\EchidnasSource.");
        dv.folder = folder;
      } else S.cfg = Object.assign(S.cfg || {}, { chargerOnly: S.cfg && S.cfg.chargerOnly != null ? S.cfg.chargerOnly : false, wifiOnly: S.cfg && S.cfg.wifiOnly != null ? S.cfg.wifiOnly : false });
      dv.name = name; draft = null;
      go({ stage: "hours" });
    };
  },
  hours() {
    backBtn(() => { draft = null; });
    bindHoursEditor();
    document.getElementById("hnext").onclick = () => {
      if (hoursPerWeek(draft.grid) < 4) { const e = document.getElementById("err"); e.textContent = "Choose at least 4 hours a week."; e.hidden = false; return; }
      S.sched = draft; draft = null; go({ stage: "agree" });
    };
  },
  agree() {
    backBtn();
    const ok = document.getElementById("ok"), st = document.getElementById("start"), err = document.getElementById("err"), msg = document.getElementById("jmsg");
    ok.onchange = () => st.disabled = !ok.checked;
    document.getElementById("jf").onsubmit = async (e) => {
      e.preventDefault();
      if (!ok.checked) return;
      const server = linkClean(document.getElementById("jsrv").value), key = document.getElementById("jkey").value;
      err.hidden = true;
      if (!linkUrlOk(server)) { err.textContent = "Use a network address like " + LINK_DEFAULT_SERVER; err.hidden = false; return; }
      st.disabled = true; st.textContent = "Joining…";
      defaults();
      try {
        try { localStorage.setItem("bz-server", server); } catch { /* fine */ }
        if (tauri) {
          S.stage = "done"; // agentStart/linkPoll only run once set up
          const port = PHONE ? 0 : await freePort();
          await agentStart(PHONE ? PHONE_AGENT : "http://127.0.0.1:" + port, server, (m) => { msg.textContent = m; }, null, key);
        }
        Object.assign(H(), { joined: Date.now(), lastBeat: 0 });
        log(`Joined the network as ${S.dev.name}`, "ok");
        S.stage = "done"; S.page = "home"; save(); render();
        notify("You're a host now", `${fmt(S.dev.offer)} offered · ${describeGrid(S.sched.grid)}. Pieces arrive while you're on.`, "ok", { os: false });
      } catch (x) {
        S.stage = "agree"; save();
        st.disabled = false; st.textContent = "Start hosting"; msg.textContent = "";
        err.textContent = (x && x.message) || String(x); err.hidden = false;
      }
    };
  },
  done() { bindApp(); },
};
/* Carry on with a host this device already has (welcome screen): its own name, space and hours. */
function carryOn(found) {
  const grid = gridOfSchedule(found.schedule).map((x) => (x ? 1 : 0));
  S.data = Object.assign({}, S.data, { name: found.owner_name || found.name || "", consents: { terms: BUSINESS.updated, privacy: BUSINESS.updated, at: Date.now() } });
  S.dev = { name: found.name || defaultDeviceName(), type: PHONE ? "phone" : "laptop", folder: found.folder, offer: found.capacity_bytes || (PHONE ? 2e9 : 50e9) };
  S.sched = { mode: "custom", preset: null, grid: grid.some(Boolean) ? grid : presetGrid("always"), words: "" };
  if (PHONE) { try { const st = JSON.parse(EchidnaHost.settings()); S.cfg = Object.assign(S.cfg || {}, { chargerOnly: st.charger_only, wifiOnly: st.wifi_only }); } catch { /* defaults */ } }
  defaults();
  Object.assign(H(), { id: found.provider_id, joined: Date.now(), lastBeat: 0 });
  S.stage = "done"; S.page = "home"; save(); render();
  agentAutoStart().then(() => { if (!LV.health) agentStartClick(); });
}
/* A free port on this laptop for a new agent: 9001, or the next one that nothing answers on. */
async function freePort() {
  for (let p = 9001; p < 9020; p++) if (!(await agentHealth("http://127.0.0.1:" + p).catch(() => null))) return p;
  return 9001;
}
function backBtn(extra) { const b = $app.querySelector("[data-back]"); if (b) b.onclick = () => { extra && extra(); go({ stage: b.dataset.back }); }; }
function bindDriveAndOffer(dv, rerender) {
  $app.querySelectorAll("[data-drive]").forEach((b) => b.onclick = () => {
    const cur = document.getElementById("folder").value.trim(), rest = cur.replace(/^[A-Za-z]:\\/, "");
    dv.folder = b.dataset.drive + (rest || "EchidnasSource"); rerender();
  });
  const folder = document.getElementById("folder"); if (folder) folder.onchange = () => { dv.folder = folder.value.trim(); rerender(); };
  const r = document.getElementById("offer");
  if (r) r.oninput = () => {
    dv.offer = +r.value * 1e9;
    document.getElementById("offerv").textContent = fmt(dv.offer);
    document.getElementById("offerh").textContent = `Up to ${fmt(maxOffer(dv.folder))} ${PHONE ? "on this phone" : "on this drive"} · only what's actually kept is used`;
  };
}

/* ---------- signed-in shell ---------- */
function hostApp() {
  defaults();
  if (locked) return S.pinReset ? forgotPinScreen() : lockScreen();
  const p = S.page, st = status();
  if (!["home", "space", "hours", "account"].includes(p)) S.page = "home";
  const body = { home: pageHome, space: pageSpace, hours: pageHours, account: pageAccount }[S.page]();
  return `<div class="shell">
    <aside class="sidebar">
      <div class="brand"><div class="logo"><img src="logo.png" alt=""></div><div><b>Echidna’s Source</b><span>Host</span></div></div>
      <div class="side-h">Hosting</div>
      ${PAGES.slice(0, 3).map((x) => `<button class="nav ${p === x.id ? "on" : ""}" data-page="${x.id}">${x.icon}<span>${x.label}</span></button>`).join("")}
      <div class="side-h">More</div>
      <button class="nav ${p === "account" ? "on" : ""}" data-page="account">${I.person}<span>Account</span></button>
      <button class="nav" data-open="notifs" data-bell>${I.bell}<span>Notifications</span></button>
      <button class="nav" data-open="help">${I.help}<span>Help</span></button>
      <div class="side-status ${st.tone}" id="side-status"><i></i><span>${esc(st.title)}</span></div>
      <div class="side-foot"><div class="avatar">${esc(initials(S.data.name))}</div><div style="min-width:0"><b>${esc(S.data.name)}</b><small>${esc(S.dev.name)}</small></div></div>
    </aside>
    <main class="main">
      <div class="m-top">
        <button class="round" data-open="notifs" data-bell aria-label="Notifications">${I.bell}</button>
        <button class="round avatar-btn" data-page="account" aria-label="Account">${esc(initials(S.data.name).slice(0, 1))}</button>
      </div>
      <div class="page" id="main" tabindex="-1">${body}</div>
    </main>
    <nav class="pillbar host-bar" aria-label="Pages">
      <div class="pills"><span class="pill-ind" aria-hidden="true"></span>${PAGES.map((x) => `<button class="pill-tab ${p === x.id ? "on" : ""}" data-page="${x.id}" aria-label="${x.label}" aria-current="${p === x.id ? "page" : "false"}">${x.icon}</button>`).join("")}</div>
      <button class="round big" data-open="togglePause" aria-label="${H().paused ? "Resume hosting" : "Pause hosting"}">${I.power}</button>
    </nav>
  </div>`;
}

/* ---------- Home ---------- */
/* The button on the status card. Live (desktop or linked): Start when the agent is offline, Turn on/off otherwise. */
function heroActKey(st) { return `${H().state}|${st.key}|${liveMode() ? agentForcedOff() : H().paused}|${LV.busy}`; }
function heroAction(st) {
  const h = H();
  if (h.state === "left") return `<button class="btn sm" data-open="rejoin">Rejoin</button>`;
  if (h.state === "suspended") return `<button class="btn ghost sm" data-open="startOver">Start over</button>`;
  if (liveMode()) {
    if (st.key === "offline") return tauri ? `<button class="btn sm" data-open="agentStart" id="pauseBtn">${I.play} Start</button>` : "";
    if (st.key === "starting" || st.key === "connecting") return "";
    const off = agentForcedOff();
    return `<button class="btn ${off ? "" : "ghost"} sm" data-open="togglePause" id="pauseBtn" ${LV.busy ? "disabled" : ""}>${off ? `${I.play} Turn on` : `${I.pause} Turn off`}</button>`;
  }
  return `<button class="btn ${h.paused ? "" : "ghost"} sm" data-open="togglePause" id="pauseBtn">${h.paused ? `${I.play} Resume` : `${I.pause} Pause`}</button>`;
}
function pageHome() {
  const h = H(), st = status(), U = usedBytes(), O = offerBytes();
  const vet = h.state === "vetting";
  return `<div class="stagger">
    <div class="page-h"><div><h1>Home</h1><p>${esc(S.dev.name)} · ${esc(h.id)}</p></div></div>
    <div class="card status-hero ${st.tone}" id="hero">
      <div class="beacon"><i></i></div>
      <div style="flex:1;min-width:0"><b class="st-title" id="st-title">${esc(st.title)}</b><div class="muted st-sub" id="st-sub">${esc(st.sub)}</div></div>
      <div id="hero-act" data-act="${esc(heroActKey(st))}">${heroAction(st)}</div>
    </div>
    <div class="stats">
      <div class="card stat"><span>Space used</span><b id="k-used">${fmt(U)}</b><small>of ${fmt(O)} offered</small></div>
      <div class="card stat"><span>Pieces kept</span><b id="k-pieces">${pieceCount()}</b><small>locked, can't be opened</small></div>
      <div class="card stat"><span>Spot-checks</span><b id="k-checks">${h.ok}</b><small id="k-checks2">${h.fail} failed</small></div>
      <div class="card stat"><span>Reputation</span><b id="k-rep">${Math.round(h.rep * 100)}</b><small>out of 100</small></div>
    </div>
    ${vet || h.state === "trusted" ? `<div class="card trust">
      <div style="display:flex;align-items:center;gap:12px;margin-bottom:10px">${I.shield}<div style="flex:1"><h3>${vet ? "Trial period" : "Trusted host"}</h3><p class="sub" style="margin:0" id="vet-txt">${vet ? `${Math.min(h.ok, RULE.auditsToPass)} of ${RULE.auditsToPass} spot-checks passed. New hosts are trusted after ${RULE.auditsToPass}.` : "You passed your trial. The network trusts this device with more pieces."}</p></div>
      <span class="pill ${vet ? "warn" : "ok"}">${vet ? "Trial" : "✓ Trusted"}</span></div>
      ${vet ? `<div class="prog"><i id="vet-bar" style="width:${Math.min(100, h.ok / RULE.auditsToPass * 100)}%"></i></div>` : ""}
    </div>` : ""}
    <div class="card">
      <h3>Today</h3><p class="sub">Your hours today. The marker is now.</p>
      ${todayStrip()}
    </div>
    <div>
      <div class="list-h">Recent activity</div>
      <div class="list feed" id="feed">${feed(8)}</div>
    </div>
  </div>`;
}
function todayStrip() {
  // linked: the network's clock (it runs fast in demo mode); otherwise this device's clock
  const sim = S.link && LV.health && LV.health.sim_now ? new Date(LV.health.sim_now.slice(0, 19)) : null;
  const n = sim && !isNaN(sim) ? sim : new Date(), d = (n.getDay() + 6) % 7, pos = (n.getHours() + n.getMinutes() / 60) / 24 * 100;
  return `<div class="strip">${Array.from({ length: 24 }, (_, h) => `<i class="${S.sched.grid[d * 24 + h] ? "on" : ""}"></i>`).join("")}<b style="left:${pos}%"></b></div>
    <div class="strip-l"><span>00</span><span>06</span><span>12</span><span>18</span><span>24</span></div>`;
}
function feed(n) {
  const a = H().activity.slice(0, n);
  if (!a.length) return `<div class="empty">Nothing yet. Activity shows up while you're hosting.</div>`;
  return a.map((x) => `<div class="li"><span class="ico pill ${x.k}" style="padding:0">${{ ok: "✓", acc: "↓", warn: "!", "": "○" }[x.k] || "•"}</span><div><div>${esc(x.t)}</div><div class="t">${ago(x.at)}</div></div></div>`).join("");
}

/* ---------- Space ---------- */
function pageSpace() {
  const h = H(), U = usedBytes(), O = offerBytes(), c = S.cfg, mx = maxOffer(S.dev.folder);
  return `<div class="stagger">
    <div class="page-h"><div><h1>Space</h1><p>What you offer and what you keep</p></div></div>
    <div class="card">
      <div class="big-num" id="sp-used">${fmt(U)} <small>of ${fmt(O)} offered</small></div>
      <div class="bar" role="img" aria-label="Space used"><i style="width:${Math.min(100, U / O * 100)}%;background:var(--accent)"></i></div>
      <div class="legend"><span><i class="dot" style="background:var(--accent)"></i>Locked pieces · ${pieceCount()}</span><span><i class="dot" style="background:var(--line)"></i>Free for pieces · ${fmt(Math.max(0, O - U))}</span></div>
      <div class="field" style="margin-top:18px">
        <label for="offer2">Space to offer · <b id="offerv">${fmt(O)}</b></label>
        <input type="range" id="offer2" min="${Math.max(minOffer(), Math.ceil(U / 1e9))}" max="${Math.round(mx / 1e9)}" step="1" value="${Math.round(O / 1e9)}">
        <span class="hint" id="offerh">Can't go below what you already keep (${fmt(U)}). Up to ${fmt(mx)} ${PHONE ? "on this phone" : "on " + esc(driveOf(S.dev.folder).root)}</span>
      </div>
    </div>
    <div>
      <div class="list-h">Pieces you keep</div>
      <p class="muted" style="font-size:13.5px;margin:0 4px 10px">Each one is a locked piece of someone's file. You only see an ID and a size: no names, no owners, no contents.</p>
      <div class="list" id="pieces">${pieceRows()}</div>
    </div>
    <div>
      <div class="list-h">Storage location</div>
      <div class="list">
                ${PHONE ? `<div class="li"><span class="row-ic">${I.folder}</span><div style="flex:1;min-width:0"><b style="font-weight:500;display:block">This app's own storage</b><div class="muted" style="font-size:13px">${fmt(driveOf(S.dev.folder).free)} free on this phone · other apps can't read it</div></div></div>`
          : `<div class="li"><span class="row-ic">${I.folder}</span><div style="flex:1;min-width:0"><b class="ell" style="font-weight:500;display:block">${esc(S.dev.folder)}</b><div class="muted" style="font-size:13px">${fmt(driveOf(S.dev.folder).free)} free on ${esc(driveOf(S.dev.folder).root)}</div></div><button class="btn ghost sm" data-open="moveFolder">Change</button></div>`}
      </div>
    </div>
    <div>
      <div class="list-h">When to host</div>
      <div class="list">
        ${PHONE ? toggleRow("wifiOnly", I.wifi, "Only on Wi-Fi", "Don't use mobile data to receive or send pieces. Off: any connection works.", c.wifiOnly)
          : liveMode() ? toggleRow("wifiOnly", I.wifi, "Only on Wi-Fi", "Laptops host on any connection the laptop has.", false, true)
          : toggleRow("wifiOnly", I.wifi, "Only on Wi-Fi", "Don't use mobile data to receive or send pieces · 🧪 simulation only", c.wifiOnly)}
        ${PHONE ? toggleRow("chargerOnly", I.bolt, "Only while charging", battery ? `Now: ${battery.charging ? "charging" : "on battery"} · ${Math.round(battery.level * 100)}%. Saves the phone's battery.` : "Saves the phone's battery.", c.chargerOnly)
          : liveMode() ? toggleRow("chargerOnly", I.bolt, "Only while charging", "Laptops host whether or not they're charging.", false, true)
          : toggleRow("chargerOnly", I.bolt, "Only while charging", battery ? `Now: ${battery.charging ? "charging" : "on battery"} · ${Math.round(battery.level * 100)}% · 🧪 simulation only` : "Saves battery on laptops and phones · 🧪 simulation only", c.chargerOnly)}
        ${toggleRow("boot", I.power, "Start when the device turns on", PHONE ? "Not available yet. Open Echidna’s Source once after the phone restarts." : tauri ? "Not available yet. Open Echidna’s Source after the device starts and it restarts your host agent." : "Not available yet", false, true)}
      </div>
      ${(PHONE || !liveMode()) && (c.wifiOnly || c.chargerOnly) ? `<p class="muted" style="font-size:12.5px;margin:8px 4px 0">If these stop you hosting during your hours, it counts as being off during your hours.</p>` : ""}
    </div>
  </div>`;
}
function toggleRow(id, icon, t, s, on, off = false) {
  return `<div class="li"${off ? ' style="opacity:.6"' : ""}><span class="row-ic">${icon}</span><div style="flex:1"><b style="font-weight:500">${t}</b><div class="muted" style="font-size:13px">${s}</div></div>
    <label class="sw"><input type="checkbox" data-cfg="${id}" ${on ? "checked" : ""} ${off ? "disabled" : ""} aria-label="${t}"><span></span></label></div>`;
}
function pieceRows() {
  if (liveMode()) {
    const n = H().liveReplicas || 0;
    return n ? `<div class="li"><span class="row-ic">${I.box}</span><div style="flex:1;min-width:0"><b>${n} locked piece${n === 1 ? "" : "s"}</b><div class="muted" style="font-size:12.5px">${fmt(usedBytes())} ${PHONE ? "in this app's storage" : "in the agent's folder"} · ${H().ok} spot-checks passed</div></div><span class="pill ok">✓ Locked</span></div>`
      : `<div class="empty">No pieces yet. They arrive while you're hosting during your hours.</div>`;
  }
  const ps = H().pieces;
  if (!ps.length) return `<div class="empty">${H().state === "left" ? "No pieces. You've left the network." : "No pieces yet. They arrive while you're hosting."}</div>`;
  return ps.slice().sort((a, b) => b.at - a.at).map((p) => `<div class="li"><span class="row-ic">${I.box}</span>
    <div style="flex:1;min-width:0"><b class="mono">${p.id.slice(0, 8)}…${p.id.slice(-4)}</b><div class="muted" style="font-size:12.5px">${fmt(p.size)} · received ${ago(p.at)} · ${p.checks} check${p.checks === 1 ? "" : "s"} passed</div></div>
    <span class="pill ${p.bad ? "warn" : "ok"}">${p.bad ? "! Failed" : "✓ Locked"}</span></div>`).join("");
}

/* ---------- Hours ---------- */
function pageHours() {
  if (!draft) draft = JSON.parse(JSON.stringify(S.sched));
  const changed = JSON.stringify(draft.grid) !== JSON.stringify(S.sched.grid);
  return `<div class="stagger">
    <div class="page-h"><div><h1>Hours</h1><p>When this device is usually on</p></div>
      <span class="pill ${scheduledNow() ? "ok" : ""}">${scheduledNow() ? "● In your hours now" : "○ Outside your hours"}</span></div>
    <div class="card"><div id="hoursbox">${hoursEditor()}</div>
      <div style="display:flex;gap:10px;justify-content:flex-end;margin-top:16px">
        <button class="btn ghost sm" id="hreset" ${changed ? "" : "disabled"}>Undo changes</button>
        <button class="btn sm" id="hsave" ${changed ? "" : "disabled"}>Save hours</button></div>
    </div>
    <div class="grid two" style="margin-top:16px">
      <div class="card"><h3>Why hours matter</h3><p class="sub" style="margin:0">New pieces go to hosts that are on right now, and the network's cloud host only stands in while nobody is. Your hours decide when you're picked.</p></div>
      <div class="card"><h3>Changing hours</h3><p class="sub" style="margin:0">If new hours leave a file uncovered, its piece moves to another host. You aren't penalised, but you may keep fewer pieces.</p></div>
    </div>
  </div>`;
}

/* ---------- Account ---------- */
function pageAccount() {
  const d = S.data, c = S.cfg, h = H();
  return `<div class="stagger">
    <div class="page-h"><div><h1>Account</h1><p>You, this device, security and preferences</p></div></div>
    <div class="card" style="display:flex;align-items:center;gap:16px">
      <div class="avatar" style="width:64px;height:64px;font-size:24px">${esc(initials(d.name))}</div>
      <div style="min-width:0;flex:1"><b style="font:600 20px var(--font-display)">${esc(d.name)}</b><div class="muted">${esc(S.dev.name)}</div>
      <div style="margin-top:6px;display:flex;gap:6px;flex-wrap:wrap"><span class="pill acc">Host since ${new Date(h.joined).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" })}</span></div></div>
    </div>
    <div><div class="list-h">You</div><div class="list">
      <div class="li"><span class="k">Name or nickname</span><input data-f="name" value="${esc(d.name)}" aria-label="Name or nickname" maxlength="40"></div>
    </div>
    <p class="muted" style="font-size:12.5px;margin:8px 4px 0">That's everything about you. No email, phone number, address or ID documents. The network only sees this device's name, your name, the space and the hours.</p></div>
    <div><div class="list-h">This device</div><div class="list">
      <div class="li"><span class="k">Device name</span><input data-dev="name" value="${esc(S.dev.name)}" maxlength="40" aria-label="Device name"></div>
      <div class="li"><span class="k">Type</span><span class="v" style="text-transform:capitalize">${esc(S.dev.type)}</span></div>
      <div class="li"><span class="k">Host ID</span><span class="v mono">${esc(h.id)}</span></div>
            ${row("link", I.power, PHONE ? "Hosting on this phone" : "Host agent", S.link ? (LV.health ? "✓ Running" : "Stopped") : tauri ? "Not running · start hosting here" : "Not linked · simulated")}
      ${S.link ? `<div class="li"><span class="k">Network</span><span class="v ell">${esc(S.link.server)}</span></div>` : ""}
      ${tauri && !PHONE && S.link ? `<div class="li"><span class="row-ic">${I.power}</span><div style="flex:1"><b style="font-weight:500">Start hosting when Windows starts</b><div class="muted" style="font-size:13px">${c.autoStart !== false ? "Hosting comes back by itself after a restart, even if this app isn't opened." : "After a restart, hosting waits until you open this app."}</div></div>
        <label class="sw"><input type="checkbox" data-cfg="autoStart" ${c.autoStart !== false ? "checked" : ""} aria-label="Start hosting when Windows starts"><span></span></label></div>` : ""}
    </div></div>
    <div><div class="list-h">Security</div><div class="list">
      <div class="li"><span class="row-ic">${I.lock}</span><div style="flex:1"><b style="font-weight:500">App lock</b><div class="muted" style="font-size:13px">${c.lockOn ? "PIN required to open · hosting keeps running" : "Ask for a PIN when the app opens"}</div></div>
        <label class="sw"><input type="checkbox" id="lockToggle" ${c.lockOn ? "checked" : ""} aria-label="App lock"><span></span></label></div>
      ${c.lockOn ? `<div class="li"><span class="k">Auto-lock</span><select id="lockAfter" class="inline-sel" aria-label="Auto-lock after">${[[0, "Immediately"], [60, "After 1 minute"], [300, "After 5 minutes"], [900, "After 15 minutes"]].map(([v, l]) => `<option value="${v}" ${c.lockAfter == v ? "selected" : ""}>${l}</option>`).join("")}</select></div>
      <div class="li click" data-open="lockNow" role="button" tabindex="0"><span class="row-ic">${I.lock}</span><span class="v">Lock now</span><span class="end">${I.chev}</span></div>` : ""}
    </div></div>
    <div><div class="list-h">Appearance</div>${themePicker()}</div>
    <div><div class="list-h">Notifications</div><div class="list">
      ${[["nFail", "Failed spot-checks", PHONE ? "Right away" : "Right away, so you can fix the folder"], ["nPiece", "New pieces", "When a piece arrives"], ["nHours", "Hours starting and ending", "A heads-up when hosting turns on or off"]].map(([id, t, s]) => `
      <div class="li"><div style="flex:1"><b style="font-weight:500">${t}</b><div class="muted" style="font-size:13px">${s}</div></div>
      <label class="sw"><input type="checkbox" data-cfg="${id}" ${c[id] ? "checked" : ""} aria-label="${t}"><span></span></label></div>`).join("")}
      <div class="li"><div style="flex:1"><b style="font-weight:500">System notifications</b><div class="muted" style="font-size:13px">Also show alerts outside the app</div></div>
      <label class="sw"><input type="checkbox" data-cfg="osNotif" ${c.osNotif ? "checked" : ""} aria-label="System notifications"><span></span></label></div>
      <div class="li click" data-open="testNotif" role="button" tabindex="0"><span class="row-ic">${I.bell}</span><span class="v">Send a test notification</span><span class="end">${I.chev}</span></div>
    </div></div>
    <div><div class="list-h">Privacy & data</div><div class="list">
      ${row("exportData", I.down, "Download my data", "JSON")}
            ${row("cookieSettings", I.lock, "Cookies and storage", prefsAllowed() ? "Preferences on" : "Essential only")}
            ${row("legal:privacy", I.doc, "Privacy policy", "")}
      ${row("legal:terms", I.doc, "Terms of service", "")}
            ${row("legal:cookies", I.doc, "Cookie policy", "")}
    </div></div>
    <div><div class="list-h">Support</div><div class="list">${row("help", I.help, "Help & about", "v0.2.0")}${row("legal:business", I.building, "Business details", "")}</div></div>
    ${tauri ? "" : `<div><div class="list-h">🧪 Demo tools</div><div class="list">
      ${row("demoPiece", I.box, "Receive a piece now", "")}
      ${row("demoFail", I.flask, "Fail the next spot-check", h.failNext ? "Armed" : "")}
          </div></div>`}
    <div><div class="list-h">Leaving</div><div class="list">
      ${h.state === "left" ? row("rejoin", I.power, "Join again as a new host", "") : h.state === "suspended" ? row("startOver", I.power, "Start over with a new trial", "") : row("leave", I.out, "Leave the network", pieceCount() ? `${pieceCount()} pieces to move` : "")}
      <div class="li click danger" data-open="deleteAcct" role="button" tabindex="0"><span class="row-ic">${I.trash}</span><span class="v">Leave and reset this app</span><span class="end">${I.chev}</span></div>
    </div></div>
  </div>`;
}
function row(open, icon, label, end) {
  return `<div class="li click" data-open="${open}" role="button" tabindex="0"><span class="row-ic">${icon}</span><span class="v">${label}</span><span class="end">${esc(end)} ${I.chev}</span></div>`;
}

/* ---------- sheets / actions ---------- */
const OPEN = {
  // legal pages are added below as "legal:privacy" etc.
  notifs: openNotifs, recovery: openRecovery, help: openHelp, leave: () => (S.link ? openLeaveLinked() : openLeave()), deleteAcct: openDelete, moveFolder: openMoveFolder,
  lockNow() { locked = true; render(); },
  link: openLink,
  testNotif() { notify("Test notification", "This is how alerts from Echidna’s Source look.", "info"); },
  exportData() {
        OPEN._exported = exportMyData(S, { device: S.dev, hours: { summary: describeGrid(S.sched.grid), grid_mon_to_sun: S.sched.grid.join("") }, settings: S.cfg,
      hosting: { host_id: H().id, joined: new Date(H().joined).toISOString(), state: H().state, spot_checks_passed: H().ok, spot_checks_failed: H().fail, reputation: +H().rep.toFixed(3),
                pieces_kept: pieceCount(), bytes_kept: usedBytes(), network: S.link ? S.link.server : null, activity: H().activity } });
    toast(OPEN._exported || "Your data was downloaded");
  },
    cookieSettings() { openCookieSettings(); },
agentStart() { agentStartClick(); },
  togglePause() {
    const h = H(); if (h.state === "left" || h.state === "suspended") return;
    if (liveMode()) {
      if (tauri && !LV.health) { agentStartClick(); return; } // agent offline: the power button starts it
      if (LV.health || S.link) {
        const off = !agentForcedOff();
        if (off && LV.health && LV.health.scheduled_online && LV.health.replicas > 0) {
          confirmBox("Turn off during your hours?", "You're inside your hours. While hosting is off, the network counts this device as unexpectedly offline: spot-checks fail to reach it, and after 12 network hours its pieces are re-made on other hosts. Being off outside your hours never counts.", "Turn off anyway", () => linkSetPaused(true));
          return;
        }
        linkSetPaused(off); return;
      }
    }
    if (!h.paused && scheduledNow() && h.pieces.length) {
      confirmBox("Pause during your hours?", "You're inside your hours. If you stay paused for 12 demo hours (2 minutes), your pieces move to other hosts. Being off outside your hours never counts.", "Pause anyway", () => setPaused(true));
    } else setPaused(!h.paused);
  },
  rejoin() {
    Object.assign(H(), { state: "vetting", ok: 0, fail: 0, bad: 0, rep: RULE.repStart, paused: false, offSince: 0, pieces: [], liveReplicas: 0, liveUsed: 0 });
    log("Joining again as a new host", "");
    if (tauri) { go({ stage: "agree" }); return; } // a new host needs a new registration (and the network key)
    save(); refresh(); notify("Welcome back", "You're hosting again. A new trial of 10 spot-checks starts now.", "ok", { os: false });
  },
  startOver() {
    confirmBox("Start over?", "This device leaves the network properly, then joins again as a new host with a new trial of 10 spot-checks. Keep the pieces folder untouched this time.", "Start new trial", () => {
      if (tauri && S.link) { openLeaveLinked(); return; } // leave properly first; then "Join again as a new host"
      H().pieces = []; OPEN.rejoin();
    });
  },
  demoPiece() { if (S.link) return toast("Demo tools are off while this app is linked to the real host agent"); if (H().state === "left" || H().state === "suspended") return toast("Not hosting right now"); receivePiece(true); },
  demoFail() { if (S.link) return toast("Demo tools are off while this app is linked to the real host agent"); H().failNext = true; save(); refresh(); toast(H().pieces.length ? "The next spot-check will fail" : "Armed. It fails once you hold a piece and a check runs."); },
};
for (const k of ["privacy", "terms", "cookies", "business"]) OPEN["legal:" + k] = () => openLegal(k);
function setPaused(p) {
  const h = H(); h.paused = p;
  log(p ? "Paused hosting" : "Resumed hosting", p ? "" : "ok"); save(); tickEngine(); refresh();
  toast(p ? "Hosting paused" : "Hosting resumed");
}

function openMoveFolder() {
  if (PHONE) return toast("On a phone the pieces stay in this app's own storage.");
  if (liveMode()) return openAgentFolder();
  const dv = { folder: S.dev.folder, offer: S.dev.offer };
  const body = () => `${driveField(dv)}<p class="muted" style="font-size:13px;margin:12px 0">${H().pieces.length ? `${H().pieces.length} pieces (${fmt(usedBytes())}) will be copied to the new folder, checked, then removed from the old one.` : "Nothing to move yet."}</p>
    <div class="field err" id="merr" hidden></div><button class="btn" id="mgo" style="width:100%">Move here</button>`;
  sheet("Storage location", `<div id="mb">${body()}</div>`, (b, close) => {
    const bind = () => {
      bindDriveAndOffer(dv, () => { b.querySelector("#mb").innerHTML = body(); bind(); });
      b.querySelector("#mgo").onclick = () => {
        const f = b.querySelector("#folder").value.trim(), err = b.querySelector("#merr");
        if (!/^[A-Za-z]:\\/.test(f) && !f.startsWith("/")) { err.textContent = "Enter a full folder path."; err.hidden = false; return; }
        if (driveOf(f).free < usedBytes()) { err.textContent = "Not enough free space on that drive."; err.hidden = false; return; }
        S.dev.folder = f; S.dev.offer = Math.min(S.dev.offer, maxOffer(f)); log(`Moved pieces to ${f}`, ""); save(); close(); refresh(); notify("Storage moved", `Pieces now live in ${f}.`, "ok", { os: false });
      };
    };
    bind();
  });
}

/* Linked to the real agent: this only tells the app where the host's folder already is. Nothing is moved. */
function openAgentFolder() {
  sheet("Storage location", `
    <p style="margin:0 0 10px">The folder that holds this host's <b>provider.json</b> and its locked pieces. Changing it here <b>doesn't move any files</b>; it only tells this app where they already are.</p>
    <p class="muted" style="font-size:13px;margin:0 0 12px">Moving pieces to another drive isn't built yet. To move them by hand: turn hosting off, stop the agent, move the whole folder, then enter its new path here.</p>
    <div class="field"><label for="afold">Folder</label><input id="afold" value="${esc(S.dev.folder || "")}" autocomplete="off" spellcheck="false"></div>
    <div class="field err" id="aferr" hidden></div>
    <button class="btn" id="afgo" style="width:100%">Use this folder</button>`, (b, close) => {
    b.querySelector("#afgo").onclick = async () => {
      const f = b.querySelector("#afold").value.trim(), err = b.querySelector("#aferr");
      const fail = (m) => { err.textContent = m; err.hidden = false; };
      if (!/^[A-Za-z]:\\/.test(f)) return fail("Enter a full folder path, like E:\\ or D:\\BZ.");
      if (tauri) {
        const id = await tauri.invoke("agent_identity", { dataDir: f }).catch(() => null);
        if (!id) return fail("That folder has no provider.json, so it isn't a host's storage folder.");
        const want = (S.link && S.link.pid) || (LV.health && LV.health.provider_id);
        if (want && id.provider_id !== want) return fail(`That folder holds a different host (${id.name || id.provider_id.slice(0, 8)}), not the one this app is linked to.`);
      }
      S.dev.folder = f; save(); close(); refresh(); toast("Storage folder set");
    };
  });
}

function openLeave(thenDelete) {
  const h = H(), n = h.pieces.length;
  sheet("Leave the network", `
    <p style="margin:0 0 12px">${n ? `Your <b>${n} pieces</b> (${fmt(usedBytes())}) are copied to other hosts first, so nobody's files are put at risk.` : "You don't keep any pieces right now."}</p>
    <div class="exit-steps" id="xs">
      <div data-x="0"><i></i><span>Tell the network you're leaving</span></div>
      <div data-x="1"><i></i><span>Copy ${n} pieces to other hosts</span></div>
      <div data-x="2"><i></i><span>Delete pieces from this device</span></div>
    </div>
    <div class="prog" style="margin:14px 0"><i id="xbar" style="width:0%"></i></div>
    <button class="btn danger-btn" id="xgo" style="width:100%">${thenDelete ? "Leave and reset this app" : "Leave the network"}</button>`, (b, close) => {
    b.querySelector("#xgo").onclick = () => {
      const btn = b.querySelector("#xgo"); btn.disabled = true; btn.textContent = "Leaving…";
      const rows = [...b.querySelectorAll("[data-x]")], bar = b.querySelector("#xbar");
      let i = 0;
      const step = () => {
        rows.forEach((r, j) => r.className = j < i ? "done" : j === i ? "run" : "");
        bar.style.width = (i / rows.length * 100) + "%";
        if (i === rows.length) {
          Object.assign(h, { state: "left", pieces: [], paused: false, offSince: 0 });
          log("Left the network", "ok"); save();
          setTimeout(() => {
            close();
            if (thenDelete) wipe(); else { refresh(); notify("You've left the network", `${n} pieces moved safely.`, "ok"); }
          }, 500);
          return;
        }
        i++; setTimeout(step, i === 2 ? 1400 : 700);
      };
      step();
    };
  });
}
function openDelete() {
  const h = H(), live = !!S.link && h.state !== "left", must = live || (h.state !== "left" && h.pieces.length);
  sheet("Leave and reset this app", `
    <p style="margin:0 0 10px">This clears everything this app keeps on this device. It can't be undone.${must ? ` ${live ? "This device is still a host" : `You keep ${h.pieces.length} pieces`}, so you'll leave the network properly first: the pieces are moved to other hosts, then removed here.` : ""} <button class="linkbtn" id="delExport">Download my data first</button></p>
    <div class="field"><label for="delc">Type DELETE to confirm</label><input id="delc" autocomplete="off" autocapitalize="characters"></div>
    <button class="btn danger-btn" id="delgo" disabled style="margin-top:14px;width:100%">${must ? "Continue" : "Reset this app"}</button>`, (b, close) => {
    const inp = b.querySelector("#delc"), g = b.querySelector("#delgo");
    b.querySelector("#delExport").onclick = () => OPEN.exportData();
    inp.oninput = () => g.disabled = inp.value.trim() !== "DELETE";
    g.onclick = () => { close(); if (live) setTimeout(() => openLeaveLinked(true), 240); else if (must) setTimeout(() => openLeave(true), 240); else wipe(); };
  });
}
function clearPops() { const g = document.getElementById("glass-stack"); if (g) g.remove(); document.querySelectorAll(".scrim").forEach((x) => x.remove()); }
function wipe() {
  clearPops();
  try { localStorage.removeItem(STORE_KEY); } catch { /* ignore */ }
  for (const k of Object.keys(S)) delete S[k];
  Object.assign(S, freshState()); locked = false; draft = null; FOUND = null; render(); toast("This app was reset");
}
function signOut() {
  clearPops();
  try { localStorage.removeItem(STORE_KEY); } catch { /* ignore */ }
  for (const k of Object.keys(S)) delete S[k];
  Object.assign(S, freshState()); locked = false; draft = null; render();
}
function openHelp() {
  const faq = [
    ["Can I see what I'm storing?", "No. Pieces are encrypted on the owner's device before they reach you. You see an ID and a size, nothing else."],
    ["Can the owners see my files?", "No. The app only reads and writes its own folder. Nothing else on your device is shared."],
    ["Will it slow my device down?", PHONE ? "Only while a piece is arriving or being checked. Use “Only on Wi-Fi” and “Only while charging” to control when." : "Only while a piece is arriving or being checked."],
    ["Does it need the same Wi-Fi as anyone?", "No. This device reaches the network over the internet through the network's relay, so it hosts from any Wi-Fi, a hotspot or mobile data. Nothing on this device is opened to the internet."],
    ["What if I turn my device off?", "Outside your hours: nothing happens. During your hours: after a short grace period it counts as unexpected, and meanwhile the network serves your pieces from its always-on cloud host. If it lasts 12 hours your pieces move to other hosts."],
    ["Do I get paid?", "Not for now: there's no billing yet. Hosting is lending space to the network."],
    ["What if a spot-check fails?", "Your reputation drops. Two failed checks, or reputation under 20, suspends hosting. Don't delete or edit the pieces folder."],
    ["How do I stop?", "Account → Leave the network. Pieces are copied to other hosts first, then removed here."],
  ];
  sheet("Help & about", `
    <div class="faq">${faq.map(([q, a]) => `<details><summary>${q}</summary><p>${a}</p></details>`).join("")}</div>
    <div class="list-h">Contact</div>
    <div class="list"><div class="li"><span class="row-ic">${I.mail}</span><span class="v">Email</span><span class="end">${bizVal(BUSINESS.supportEmail)}</span></div>
      <div class="li"><span class="row-ic">${I.help}</span><span class="v">Grievance Officer</span><span class="end">${bizVal(BUSINESS.grievanceEmail)}</span></div></div>
    <div class="list-h">Legal</div>
    ${legalFooter()}
    <div class="about"><div class="logo"><img src="logo.png" alt=""></div><b>Echidna’s Source</b><span class="muted">Version 0.2.0 · Hack With Hyderabad 4.0</span></div>`, (b) => bindLegalLinks(b));
}

/* ---------- bindings for the signed-in app ---------- */
function bindApp() {
  if (locked) { if (S.pinReset) bindForgot(); else bindLock(); return; }
  document.onkeydown = null;
  slideIndicator(); bindPillDrag(); bindThemePicker(); updateBells(); bindLegalLinks($app);
  const goPage = (page) => { if (S.page !== page) { if (S.page === "hours") draft = null; S.page = page; save(); render(); document.querySelector(".main").scrollTop = 0; } };
  $app.querySelectorAll("[data-page]").forEach((b) => b.onclick = () => { if (!swallowClick) goPage(b.dataset.page); });
  $app.querySelectorAll("[data-open]").forEach((el) => onKeyActivate(el, () => OPEN[el.dataset.open] && OPEN[el.dataset.open]()));
  const so = document.getElementById("signout"); if (so) onKeyActivate(so, () => confirmBox("Sign out?", "Hosting stops on this device until you sign in again. Your pieces stay in the folder.", "Sign out", signOut));

  $app.querySelectorAll("[data-f]").forEach((inp) => inp.onchange = () => { S.data[inp.dataset.f] = inp.value.trim(); save(); toast("Saved"); refresh(); });
  $app.querySelectorAll("[data-dev]").forEach((inp) => inp.onchange = () => { if (!inp.value.trim()) return; S.dev[inp.dataset.dev] = inp.value.trim(); save(); toast("Saved"); refresh(); });
  $app.querySelectorAll("[data-cfgtext]").forEach((inp) => inp.onchange = () => { S.cfg[inp.dataset.cfgtext] = inp.value.trim(); save(); toast("Saved"); });
  $app.querySelectorAll("[data-cfg]").forEach((inp) => inp.onchange = () => {
    S.cfg[inp.dataset.cfg] = inp.checked; save();
    if (inp.dataset.cfg === "osNotif" && inp.checked && !window.__TAURI__ && "Notification" in window && Notification.permission === "default") Notification.requestPermission();
    if (inp.dataset.cfg === "autoStart") { syncAutostart().then((x) => { toast(x ? "Hosting will start with Windows" : "Hosting won't start with Windows"); refresh(); }); }
    if (["wifiOnly", "chargerOnly"].includes(inp.dataset.cfg)) { if (PHONE) EchidnaHost.setConditions(!!S.cfg.chargerOnly, !!S.cfg.wifiOnly); tickEngine(); refresh(); }
  });
  const lt = document.getElementById("lockToggle");
  if (lt) lt.onchange = () => {
    if (lt.checked) { lt.checked = false; setupPin(() => { refresh(); toast("App lock is on"); }); }
    else { S.cfg.lockOn = false; S.cfg.pinHash = ""; save(); refresh(); toast("App lock is off"); }
  };
  const la = document.getElementById("lockAfter"); if (la) la.onchange = () => { S.cfg.lockAfter = +la.value; save(); };

  // space
  const o2 = document.getElementById("offer2");
  if (o2) {
    o2.oninput = () => { document.getElementById("offerv").textContent = fmt(+o2.value * 1e9); };
    o2.onchange = () => { S.dev.offer = +o2.value * 1e9; save(); refresh(); if (S.link) agentApplySettings("Space"); else toast(`Offering ${fmt(S.dev.offer)}`); };
  }

  // hours
  if (S.page === "hours") {
    const sync = () => {
      const changed = JSON.stringify(draft.grid) !== JSON.stringify(S.sched.grid);
      document.getElementById("hsave").disabled = !changed; document.getElementById("hreset").disabled = !changed;
    };
    bindHoursEditor(sync);
    document.getElementById("hreset").onclick = () => { draft = null; refresh(); };
    document.getElementById("hsave").onclick = () => {
      if (hoursPerWeek(draft.grid) < 4) { toast("Choose at least 4 hours a week"); return; }
      S.sched = JSON.parse(JSON.stringify(draft)); draft = null; H().offSince = 0;
      log(`Hours changed: ${describeGrid(S.sched.grid)}`, ""); save(); tickEngine(); refresh();
      if (S.link) agentApplySettings("Hours");
      else notify("Hours saved", "If a file is no longer covered, its piece moves to another host. No penalty.", "ok", { os: false });
    };
  }

}

/* ---------- the engine (plain browser only): heartbeats, pieces, spot-checks (simulated) ---------- */
let lastTick = Date.now(), lastSched = null, beatN = 0;
function receivePiece(force) {
  const h = H(), free = offerBytes() - usedBytes();
  if (free < 30e6) { if (force) toast("No free space offered"); return; }
  const size = Math.min(free * 0.9, Math.round((30 + Math.random() * Math.random() * 1400) * 1e6));
  const p = { id: hex(16), size, at: Date.now(), checks: 0 };
  h.pieces.push(p);
  log(`Received a locked piece · ${fmt(size)}`, "acc");
  if (S.cfg.nPiece) notify("New piece", `${fmt(size)} locked piece received and stored.`, "acc", { os: false });
  save(); softRefresh();
}
function spotCheck() {
  const h = H(); if (!h.pieces.length) return;
  const p = h.pieces[Math.floor(Math.random() * h.pieces.length)];
  const ok = !h.failNext, before = h.activity.length && h.activity[0];
  h.failNext = false;
  h.rep = (1 - RULE.alpha) * h.rep + RULE.alpha * (ok ? 1 : 0);
  if (ok) {
    h.ok++; p.checks++; p.bad = false;
    if (h.state === "vetting" && h.ok >= RULE.auditsToPass) {
      h.state = "trusted"; log("Trial finished: you're a trusted host", "ok");
      notify("Trial passed", `${RULE.auditsToPass} spot-checks passed. You're a trusted host now.`, "ok");
    } else if (h.ok % 5 === 0) log(`Spot-check passed on ${p.id.slice(0, 8)}… (${h.ok} total)`, "ok");
  } else {
    h.fail++; h.bad++; p.bad = true;
    log(`Spot-check FAILED on ${p.id.slice(0, 8)}…`, "warn");
    if (h.bad >= RULE.suspendAfterBad || h.rep < RULE.suspendBelow) {
      h.state = "suspended"; h.pieces = [];
      log("Suspended after a second failed check", "warn");
      notify("Hosting suspended", "A second failed check. Your pieces are being rebuilt on other hosts.", "warn");
    } else if (S.cfg.nFail) notify("Spot-check failed", "A piece didn't match. Don't edit or delete files in your pieces folder.", "warn");
  }
  save();
  if (h.activity[0] !== before) softRefresh(); else paintLive();
}
function tickEngine() {
  if (S.stage !== "done" || !S.host || S.link) return; // linked: the real agent does this
  if (tauri) return; // desktop app: numbers only ever come from the real agent, never from the demo simulation
  const h = H(), now = Date.now(), dt = Math.min(10, (now - lastTick) / 1000); lastTick = now;
  if (h.state === "left" || h.state === "suspended") return;
  const sched = scheduledNow();
  if (lastSched !== null && sched !== lastSched && S.cfg.nHours) {
    notify(sched ? "Your hours started" : "Your hours ended", sched ? (h.paused ? "You're paused. Resume to keep your pieces safe." : "Hosting is on.") : "Off as scheduled. No penalty.", "info");
  }
  lastSched = sched;
  const st = status();
  if (st.key === "on") {
    h.lastBeat = now; h.offSince = 0;
        beatN++;
    if (beatN % 2 === 0) spotCheck();
    if ((beatN % 5 === 0 || !h.pieces.length) && usedBytes() < offerBytes() * 0.85 && Math.random() < 0.6) receivePiece();
  } else if (sched && (st.key === "paused" || st.key === "wait")) {
    if (!h.offSince) h.offSince = now;
    const off = (now - h.offSince) / 1000;
    if (off >= RULE.lostAfterSimH * RULE.simHourS && h.pieces.length) {
      const n = h.pieces.length; h.pieces = [];
      log(`${n} pieces moved to other hosts after 12 demo hours off during your hours`, "warn");
      notify("Pieces moved away", `You were off during your hours for 12 demo hours, so ${n} pieces were rebuilt on other hosts.`, "warn");
      softRefresh();
    }
  } else h.offSince = 0;
  save();
}
/* re-render only when the user isn't typing or in a sheet */
function softRefresh() {
  if (S.stage !== "done" || locked) return;
  const a = document.activeElement;
  if (document.querySelector(".scrim") || (a && /INPUT|SELECT|TEXTAREA/.test(a.tagName) && a.type !== "checkbox") || (S.page === "hours")) { paintLive(); return; }
  refresh();
}
function paintLive() {
  if (S.stage !== "done" || locked) return;
  const st = status(), h = H(), set = (id, v) => { const el = document.getElementById(id); if (el && el.textContent !== v) el.textContent = v; };
  set("st-title", st.title); set("st-sub", st.sub);
  const hero = document.getElementById("hero"); if (hero) hero.className = `card status-hero ${st.tone}`;
  const act = document.getElementById("hero-act"), ak = heroActKey(st);
  if (act && act.dataset.act !== ak) {
    act.dataset.act = ak; act.innerHTML = heroAction(st);
    act.querySelectorAll("[data-open]").forEach((el) => onKeyActivate(el, () => OPEN[el.dataset.open] && OPEN[el.dataset.open]()));
  }
  const ss = document.getElementById("side-status"); if (ss) { ss.className = `side-status ${st.tone}`; ss.querySelector("span").textContent = st.title; }
  set("k-used", fmt(usedBytes())); set("k-pieces", String(pieceCount()));
  set("k-checks", String(h.ok)); set("k-checks2", `${h.fail} failed`); set("k-rep", String(Math.round(h.rep * 100)));
  }
setInterval(() => { tickEngine(); paintLive(); }, RULE.beatS * 1000);
setInterval(paintLive, 1000);
window.addEventListener("online", () => { tickEngine(); paintLive(); });
window.addEventListener("offline", () => { tickEngine(); paintLive(); });

/* ---------- boot ---------- */
if (S.stage === "done") { defaults(); if (S.cfg.lockOn && S.cfg.pinHash) locked = true; lastSched = scheduledNow(); if (S.link && !tauri) { linkStart(); setTimeout(linkPoll, 0); } }
// desktop app, not linked: throw away numbers an older version simulated, so only real writes ever show
if (tauri && S.stage === "done" && S.host && !S.link && S.host.state !== "left" && (S.host.pieces.length || S.host.ok || S.host.state !== "vetting")) {
  Object.assign(S.host, { state: "vetting", pieces: [], ok: 0, fail: 0, bad: 0, rep: RULE.repStart, activity: [], lastBeat: 0, offSince: 0, failNext: false });
  save();
}
if (S.host) for (const k of ["earned", "held", "released", "forfeited", "balance", "payouts", "days"]) delete S.host[k]; // no billing any more
loadDrives();
render();
if (tauri && S.stage === "done") setTimeout(agentAutoStart, 0); // poll the agent every few seconds; start it if it's down
