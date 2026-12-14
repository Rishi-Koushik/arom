/* Clear Sky: requester app prototype (UI only).
   - Email codes for individual accounts come from the network's mail server (CONTRACT-CHANGES #7). Company sign-up
     and parental consent still use codes shown on screen, labelled DEMO.
   - Domain existence is checked for real by the Rust side (DNS lookup) when running inside Tauri;
     in a plain browser it falls back to a format-only check, also labelled.
   - State is kept in localStorage so a reload keeps you signed in. */

const $app = document.getElementById("app");
const tauri = window.__TAURI__ && window.__TAURI__.core;

/* Demo mode (phone, when the network can't be reached): a separate, local-only account in "bz-req-demo".
   The real account in "bz-req" is never read or changed while the demo runs. See demo.js. */
let DEMO_ON = false; try { DEMO_ON = localStorage.getItem("bz-demo") === "1"; } catch { /* no storage: no demo */ }
const reqKey = () => (DEMO_ON ? "bz-req-demo" : "bz-req");
const S = load() || { stage: "welcome", kind: null, data: {}, page: "profile" };
function save() { try { localStorage.setItem(reqKey(), JSON.stringify(S)); } catch { /* storage may be blocked */ } }
function load() { try { return JSON.parse(localStorage.getItem(reqKey())); } catch { return null; } }
function go(patch) { Object.assign(S, patch); save(); render(); }

/* ---------- themes: system / light / dark / black (extra dark) ---------- */
const THEMES = [["system", "System", "sys"], ["light", "Light", document.documentElement.classList.contains("phone") ? "p-light" : "light"], ["dark", "Dark", document.documentElement.classList.contains("phone") ? "p-dark" : "dark"], ["black", "Extra dark", "black"],
  ...([["sea", "Deep sea", "p-sea"], ["rose", "Rose marble", "p-rose"], ["stone", "Stone indigo", "p-stone"], ["basalt", "Basalt", "p-basalt"], ["lilac", "Lilac plum", "p-lilac"], ["riso", "Riso teal", "p-riso"], ["clay", "Raw clay", "p-clay"], ["petrol", "Petrol ivory", "p-petrol"], ["exp1", "Exp 1", "p-exp1"], ["exp2", "Exp 2", "p-exp2"], ["exp3", "Exp 3", "p-exp3"], ["exp4", "Exp 4", "p-exp4"], ["exp5", "Exp 5", "p-exp5"], ["exp6", "Exp 6", "p-exp6"], ["exp7", "Exp 7", "p-exp7"], ["exp8", "Exp 8", "p-exp8"]])];
const mq = window.matchMedia("(prefers-color-scheme: dark)");
let themeMem = "system";
function themePref() { try { return localStorage.getItem("bz-theme") || themeMem; } catch { return themeMem; } }
function applyTheme() {
  const p = themePref();
  document.documentElement.dataset.theme = p === "system" ? (mq.matches ? "dark" : "light") : p;
}
// the theme is a preference: it is only written to storage if the person allowed preferences (see legal.js)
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

/* ---------- tiny helpers ---------- */
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const initials = (n) => (n || "?").trim().split(/\s+/).map((w) => w[0]).slice(0, 2).join("").toUpperCase();
function toast(msg) {
  const t = document.getElementById("toast");
  t.textContent = msg; t.classList.add("show");
  clearTimeout(toast._t); toast._t = setTimeout(() => t.classList.remove("show"), 2600);
}
const I = {
  user: '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><circle cx="12" cy="8" r="4"/><path d="M4 21c1.5-4 4.5-6 8-6s6.5 2 8 6"/></svg>',
  building: '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><rect x="4" y="3" width="11" height="18" rx="1.5"/><path d="M15 9h4.5a.5.5 0 0 1 .5.5V21M8 7h3M8 11h3M8 15h3M3 21h18"/></svg>',
  chev: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="m9 6 6 6-6 6"/></svg>',
  back: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="m15 6-6 6 6 6"/></svg>',
  home: '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3 11.5 12 4l9 7.5"/><path d="M5.5 10v9.5h13V10"/><path d="M10 19.5v-5h4v5"/></svg>',
  disk: '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><ellipse cx="12" cy="6" rx="8" ry="3"/><path d="M4 6v6c0 1.7 3.6 3 8 3s8-1.3 8-3V6M4 12v6c0 1.7 3.6 3 8 3s8-1.3 8-3v-6"/></svg>',
  shield: '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M12 3 5 6v5c0 4.5 3 8.3 7 10 4-1.7 7-5.5 7-10V6l-7-3Z"/><path d="m9 12 2 2 4-4"/></svg>',
  person: '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><circle cx="12" cy="8" r="4"/><path d="M4 21c1.5-4 4.5-6 8-6s6.5 2 8 6"/></svg>',
  mail: '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><rect x="3" y="5" width="18" height="14" rx="2"/><path d="m3 7 9 6 9-6"/></svg>',
  globe: '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.5 2.5 3.8 5.5 3.8 9s-1.3 6.5-3.8 9c-2.5-2.5-3.8-5.5-3.8-9S9.5 5.5 12 3Z"/></svg>',
  cone: '<svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"><path d="M9.5 4h5l4 15h-13l4-15Z"/><path d="M8.2 9h7.6M6.9 14h10.2M3 21h18"/></svg>',
  doc: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8l-5-5Z"/><path d="M14 3v5h5M9 13h6M9 17h4"/></svg>',
  photo: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><rect x="3" y="4" width="18" height="16" rx="2"/><circle cx="9" cy="10" r="2"/><path d="m21 16-5-5-9 9"/></svg>',
  video: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><rect x="3" y="6" width="13" height="12" rx="2"/><path d="m16 10 5-3v10l-5-3"/></svg>',
  audio: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M9 18V5l11-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="17" cy="16" r="3"/></svg>',
  zip: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><rect x="4" y="3" width="16" height="18" rx="2"/><path d="M12 3v2m0 2v2m0 2v2m-2 2h4v3h-4z"/></svg>',
  other: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="6" cy="12" r="1.5"/><circle cx="12" cy="12" r="1.5"/><circle cx="18" cy="12" r="1.5"/></svg>',
};

/* ---------- validation ---------- */
const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;
const DOMAIN_RE = /^(?!-)[a-z0-9-]{1,63}(?<!-)(\.(?!-)[a-z0-9-]{1,63}(?<!-))*\.[a-z]{2,}$/i;
const FREE_MAIL = ["gmail.com", "yahoo.com", "outlook.com", "hotmail.com", "icloud.com", "proton.me", "rediffmail.com", "live.com"];

/* ---------- screens ---------- */
function render() {
  const view = {
    welcome, signin, details, verifyEmail, parentConsent, verifyDomain, done: S.kind === "company" ? companyHome : userApp,
  }[S.stage] || welcome;
  $app.innerHTML = view() + (S.stage !== "done" || S.kind === "company" ? `<button class="theme-fab" id="themeFab" aria-label="Change theme (now ${themePref()})" title="Theme">${MOON}</button>` : "");
  bind[S.stage] && bind[S.stage]();
  const fab = document.getElementById("themeFab");
  if (fab) fab.onclick = () => {
    const ids = THEMES.map((t) => t[0]), next = ids[(ids.indexOf(themePref()) + 1) % ids.length];
    setTheme(next); fab.setAttribute("aria-label", `Change theme (now ${next})`);
    toast("Theme: " + THEMES.find((t) => t[0] === next)[1]);
  };
  if (S.stage === "done" && S.kind !== "company") bindApp();
  bindLegalLinks($app);
  a11yPass($app);
  showConsentBanner();
  if (typeof demoMark === "function") demoMark();
}

function steps(n, total) {
  return `<div class="steps" aria-label="Step ${n} of ${total}">${Array.from({ length: total }, (_, i) => `<i class="${i < n ? "on" : ""}"></i>`).join("")}</div>`;
}
const totalSteps = () => (S.kind === "company" ? 4 : S.data.age === "minor" ? 4 : 3);

function welcome() {
  return `<div class="onb"><div class="onb-card stagger">
    <div class="brand"><div class="logo"><img src="logo.png" alt=""></div><div><b>Clear Sky</b><span>Spare space, shared safely</span></div></div>
    <h1 id="main" tabindex="-1">Store your files on other people's spare space.</h1>
    <p class="lede">Your files are locked on your device, then kept on other people's devices that are on, with the network's own cloud server standing in when nobody else is.</p>
    <p class="muted" style="margin:0 0 12px;font-size:14px;font-weight:600">Who is this account for?</p>
    <div class="choice">
      <button data-kind="individual"><span class="ic">${I.user}</span><span><b>Individual</b><small>For your own photos, documents and backups</small></span><span class="chev">${I.chev}</span></button>
      <button data-kind="company"><span class="ic">${I.building}</span><span><b>Company</b><small>For a team or organisation with its own domain</small></span><span class="chev">${I.chev}</span></button>
    </div>
    <p class="muted" style="margin:16px 0 0;font-size:14px">Already have an account? <button type="button" class="linkbtn" id="toSignin">Sign in</button></p>
    ${netLine()}
    ${legalFooter()}
  </div></div>`;
}

/* Which network this app talks to (the coordinator, on the internet). */
function netLine() {
  return `<div class="muted" id="netLine" style="margin:10px 0 0;font-size:12.5px">Network: <b style="color:var(--ink-2)">${esc(netServer())}</b> · <button type="button" class="linkbtn" id="netEdit">Change</button>
    <form id="netForm" style="display:none"><div style="display:flex;gap:8px;margin-top:8px"><input id="netUrl" value="${esc(netServer())}" aria-label="Network address" autocapitalize="off" spellcheck="false" style="flex:1"><button class="btn sm" type="submit">Save</button></div></form>
    <span id="netMsg" style="display:block;margin-top:4px"></span></div>`;
}
function bindNetLine() {
  const e = document.getElementById("netEdit"); if (!e) return;
  const f = document.getElementById("netForm"), m = document.getElementById("netMsg");
  e.onclick = () => { const open = f.style.display === "none"; f.style.display = open ? "block" : "none"; if (open) document.getElementById("netUrl").focus(); };
  f.onsubmit = async (ev) => {
    ev.preventDefault();
    try { setNetServer(document.getElementById("netUrl").value); } catch (err) { m.textContent = err.message; return; }
    m.textContent = "Checking…";
    try { await api("/api/clock", { auth: false }); render(); toast("Connected to " + netServer()); }
    catch (err) { m.textContent = "Saved, but it can't be reached right now: " + netErrText(err); }
  };
}

function signin() {
  return `<div class="onb"><div class="onb-card enter">
    <button class="back" data-back="welcome">${I.back} Back</button>
    <h1 id="main" tabindex="-1">Sign in</h1>
    <p class="lede">Your password unlocks your files on this device. It's never sent anywhere.</p>
    <form id="f" novalidate>
      <div class="field"><label for="email">Email</label><input id="email" type="email" required autocomplete="email" value="${esc(S.data.email)}"></div>
      <div class="field"><label for="pw">Password</label><input id="pw" type="password" required autocomplete="current-password"></div>
      <div class="field err" id="err" hidden></div>
      <button class="btn" type="submit" id="go">Sign in</button>
      <p class="muted" style="margin:0;font-size:13.5px">Forgot your password? <button type="button" class="linkbtn" id="useKit">Use your recovery kit</button></p>
      <input type="file" id="kitFile" accept=".json,application/json" hidden>
    </form>
    ${netLine()}
  </div></div>`;
}
async function enterApp(email, name) {
  Object.assign(S.data, { email: email || S.data.email, name: name || S.data.name || (email || "").split("@")[0] });
  S.files = (S.files || []).filter((f) => !f.net);
  go({ stage: "done", kind: "individual", page: "storage" });
  netAfterUnlock();
}

function details() {
  const d = S.data, co = S.kind === "company";
  return `<div class="onb"><div class="onb-card enter">
    <button class="back" data-back="welcome">${I.back} Back</button>
    ${steps(1, totalSteps())}
    <h1 id="main" tabindex="-1">${co ? "Tell us about your company" : "Create your account"}</h1>
    <p class="lede">${co ? "We'll verify your work email and that your domain exists." : "We only ask for what we need. Your password never leaves this device: it's what locks your files."}</p>
    <form id="f" novalidate>
      <p class="muted" style="margin:0;font-size:12.5px">Every field is needed unless it says optional.</p>
      ${co ? `
        <div class="field"><label for="company">Company name</label><input id="company" required value="${esc(d.company)}" autocomplete="organization"></div>
        <div class="field"><label for="domain">Company domain</label><input id="domain" required placeholder="example.com" value="${esc(d.domain)}" autocapitalize="off" spellcheck="false"></div>
        <div class="field"><label for="name">Your name</label><input id="name" required value="${esc(d.name)}" autocomplete="name"></div>
        <div class="field"><label for="email">Work email</label><input id="email" type="email" required placeholder="you@example.com" value="${esc(d.email)}" autocomplete="email" aria-describedby="emailHint"><span class="hint" id="emailHint">Must be on your company domain.</span></div>
        <label class="check"><input type="checkbox" id="adult" ${d.age === "adult" ? "checked" : ""}> <span>I'm 18 or older and allowed to create this account for my organisation.</span></label>
      ` : `
        <div class="field"><label for="name">What should we call you?</label><input id="name" required value="${esc(d.name)}" autocomplete="given-name" aria-describedby="nameHint"><span class="hint" id="nameHint">Shown only to you, in the app.</span></div>
        <div class="field"><label for="email">Email</label><input id="email" type="email" required value="${esc(d.email)}" autocomplete="email" aria-describedby="mailHint"><span class="hint" id="mailHint">For sign-in codes and important account emails.</span></div>
        <fieldset class="field radios"><legend>Your age</legend>
          <label><input type="radio" name="age" value="adult" ${d.age !== "minor" ? "checked" : ""}> I'm 18 or older</label>
          <label><input type="radio" name="age" value="minor" ${d.age === "minor" ? "checked" : ""}> I'm under 18</label>
        </fieldset>
        <div class="age-box" id="parentBox" ${d.age === "minor" ? "" : "hidden"}>
          <p style="margin:0;font-size:13.5px">Under Indian law, a parent or guardian must agree before you can use Clear Sky. We'll email them a code, and only use their email for this.</p>
          <div class="field"><label for="parent">Parent or guardian's email</label><input id="parent" type="email" value="${esc(d.parentEmail)}" autocomplete="off"></div>
        </div>
      `}
      <div class="field"><label for="pw">Password</label><input id="pw" type="password" required minlength="10" autocomplete="new-password" aria-describedby="pwHint"><span class="hint" id="pwHint">At least 10 characters. We can't reset it: nobody else holds your key.</span></div>
      <label class="check"><input type="checkbox" id="terms"> <span>I agree to the <button type="button" class="linkbtn" data-legal="terms">Terms of service</button> and have read the <button type="button" class="linkbtn" data-legal="privacy">Privacy policy</button>.</span></label>
      <label class="check"><input type="checkbox" id="news" ${d.news ? "checked" : ""}> <span>Email me product news, at most once a month (optional). Unsubscribe any time.</span></label>
      <div class="field err" id="err" hidden></div>
      <button class="btn" type="submit">Continue</button>
    </form>
  </div></div>`;
}

/* Sign-up email check (CONTRACT-CHANGES #7): the code comes from the network's mail server. S.mail = { sent, why, at, wait }. */
function verifyEmail() {
  if (S.kind === "company") return verifyEmailDemo();
  const m = S.mail || {}, req = !!(S.net && S.net.email && S.net.email.required);
  return `<div class="onb"><div class="onb-card enter">
    <button class="back" data-back="details">${I.back} Back</button>
    ${steps(2, totalSteps())}
    <div class="choice" style="margin-bottom:18px"><div style="display:flex;gap:14px;align-items:center"><span class="ic" style="width:48px;height:48px;border-radius:14px;display:grid;place-items:center;background:var(--accent-soft);color:var(--accent)">${I.mail}</span><span class="muted">${m.sent ? "Sent to" : "Not sent yet:"} <b style="color:var(--ink)">${esc(S.data.email)}</b></span></div></div>
    <h1 id="main" tabindex="-1">${m.sent ? "Check your email" : "Verify your email"}</h1>
    <p class="lede">${m.sent ? "Enter the 10-character code from the email. It works once, for 30 minutes." : esc(m.why || "This network couldn't send your code.")}</p>
    ${m.sent ? "" : `<div class="note" style="margin-bottom:14px"><span>!</span><span>Your account is created. ${req ? "This network keeps uploads paused until your email is verified." : "You can still upload files."} You can send the code later from Profile → Email.</span></div>`}
    <form id="f" novalidate>
      <div class="field"><label for="code">Code from the email</label><input id="code" autocomplete="one-time-code" autocapitalize="characters" spellcheck="false" maxlength="16" placeholder="ABCDE-FGHJK" style="font-family:ui-monospace,Consolas,monospace;font-size:18px;letter-spacing:.14em;text-transform:uppercase"></div>
      <div class="field err" id="err" hidden></div>
      <button class="btn" type="submit">Verify email</button>
      <p class="muted" style="margin:0;font-size:13.5px">${m.sent ? "No email? Check spam, or " : ""}<button type="button" class="linkbtn" id="resend">${m.sent ? "send a new code" : "Try sending it again"}</button> · <button type="button" class="linkbtn" id="later">Do this later</button></p>
    </form>
  </div></div>`;
}

/* After the email step: on to parental consent (under-18s) or into the app. */
function afterEmail(verified, note) {
  delete S.mail;
  const msg = note || (verified ? "Email verified." : "You can verify your email any time in Profile → Email.");
  if (S.data.age === "minor") { go({ stage: "parentConsent", parentCode: newCode() }); toast(msg + " Now ask your parent or guardian."); }
  else { go({ stage: "done", page: "profile" }); toast(verified ? "Email verified. Welcome!" : "Welcome! " + msg); }
}

/* Disable a button for `s` seconds, counting down in its label. */
function cooldownBtn(btn, s, label) {
  const end = Date.now() + s * 1000;
  btn.disabled = true;
  (function tick() {
    if (!btn.isConnected) return;
    const left = Math.ceil((end - Date.now()) / 1000);
    if (left <= 0) { btn.disabled = false; btn.textContent = label; return; }
    btn.textContent = `${label} (${left} s)`;
    setTimeout(tick, 1000);
  })();
}

/* Company sign-up is still a demo (no company accounts on the network yet): the code is shown on screen. */
function verifyEmailDemo() {
  return `<div class="onb"><div class="onb-card enter">
    <button class="back" data-back="details">${I.back} Back</button>
    ${steps(2, totalSteps())}
    <div class="choice" style="margin-bottom:18px"><div style="display:flex;gap:14px;align-items:center"><span class="ic" style="width:48px;height:48px;border-radius:14px;display:grid;place-items:center;background:var(--accent-soft);color:var(--accent)">${I.mail}</span><span class="muted">Demo · nothing is sent to <b style="color:var(--ink)">${esc(S.data.email)}</b></span></div></div>
    <h1 id="main" tabindex="-1">Verify your work email</h1>
    <p class="lede">Company accounts are a demo for now, so no email is sent. Enter the 6-digit demo code shown below.</p>
    <form id="f" novalidate>
      <div class="otp">${Array.from({ length: 6 }, (_, i) => `<input inputmode="numeric" maxlength="1" aria-label="Digit ${i + 1}" data-i="${i}">`).join("")}</div>
      <div class="note"><span>🧪</span><span><b>Demo:</b> no mail server is connected yet. Your code is <b>${S.code}</b>.</span></div>
      <div class="field err" id="err" hidden></div>
      <button class="btn" type="submit">Verify email</button>
      <p class="muted" style="margin:0;font-size:13.5px">Need another? <button type="button" class="linkbtn" id="resend">Show a new demo code</button></p>
    </form>
  </div></div>`;
}

/* Under-18s: a parent or guardian confirms by email code before the account is usable (DPDP Act s.9). */
function parentConsent() {
  return `<div class="onb"><div class="onb-card enter">
    <button class="back" data-back="details">${I.back} Back</button>
    ${steps(3, 4)}
    <h1 id="main" tabindex="-1">Ask your parent or guardian</h1>
    <p class="lede">Your parent or guardian (<b>${esc(S.data.parentEmail)}</b>) needs to read what Clear Sky does and what it keeps about you, then agree. They give you the code to enter here.</p>
    <form id="f" novalidate>
      <div class="otp">${Array.from({ length: 6 }, (_, i) => `<input inputmode="numeric" maxlength="1" aria-label="Digit ${i + 1}">`).join("")}</div>
      <div class="note"><span>🧪</span><span><b>Demo:</b> no mail server yet. The parent's code is <b>${S.parentCode}</b>.</span></div>
      <label class="check"><input type="checkbox" id="pok"> <span>My parent or guardian has read the Privacy policy and agrees to me using Clear Sky.</span></label>
      <div class="field err" id="err" hidden></div>
      <button class="btn" type="submit">Record consent</button>
      <p class="muted" style="margin:0;font-size:13px">They can withdraw consent at any time with a <button type="button" class="linkbtn" data-legal="request">data request</button>. Your account and files are then deleted.</p>
    </form>
  </div></div>`;
}

function verifyDomain() {
  const dom = S.data.domain;
  return `<div class="onb"><div class="onb-card enter">
    <button class="back" data-back="verifyEmail">${I.back} Back</button>
    ${steps(3, 4)}
    <h1 id="main" tabindex="-1">Verify your domain</h1>
    <p class="lede">We check that <b>${esc(dom)}</b> exists on the internet before creating a company account.</p>
    <div class="card" style="display:grid;gap:12px">
      <div style="display:flex;gap:12px;align-items:center"><span style="color:var(--accent)">${I.globe}</span><b style="font-size:16px">${esc(dom)}</b><span class="pill" id="dstate" style="margin-left:auto">Not checked</span></div>
      <div id="dres" class="muted" style="font-size:13.5px">Press “Check domain” to look it up.</div>
      <div class="list-h" style="margin:6px 0 0">Next (coming later): prove you own it</div>
      <div class="muted" style="font-size:13.5px">Add this TXT record at your DNS provider. Ownership checks aren't built yet.</div>
      <div class="code">bz-verify=${S.txt}</div>
    </div>
    <div style="display:grid;gap:10px;margin-top:16px">
      <button class="btn" id="check">Check domain</button>
      <button class="btn ghost" id="next" disabled>Continue</button>
    </div>
  </div></div>`;
}

function companyHome() {
  return `<div class="onb"><div class="onb-card enter" style="max-width:640px">
    <div class="brand"><div class="logo"><img src="logo.png" alt=""></div><div><b>${esc(S.data.company)}</b><span>${esc(S.data.domain)} · <span class="pill ok">✓ domain found</span></span></div></div>
    <div class="card uc">
      <div>
        <div class="cone">${I.cone}</div>
        <h2 id="main" tabindex="-1">Company workspace is under construction</h2>
        <p>Your company account is set up. Team members, shared storage and admin controls are coming next.</p>
        <div class="stripes"></div>
      </div>
    </div>
    <div style="text-align:center;margin-top:16px"><button class="btn ghost sm" id="signout">Sign out</button></div>
    ${legalFooter()}
  </div></div>`;
}

/* ---------- bindings for onboarding ---------- */
const bind = {
  welcome() {
    $app.querySelectorAll("[data-kind]").forEach((b) => b.onclick = () => go({ stage: "details", kind: b.dataset.kind, data: {} }));
    document.getElementById("toSignin").onclick = () => go({ stage: "signin", kind: "individual" });
    bindNetLine();
  },
  signin() {
    backBtn(); bindNetLine();
    const f = document.getElementById("f"), err = document.getElementById("err"), btn = document.getElementById("go");
    const busy = (on, label) => { btn.disabled = on; btn.textContent = label; };
    f.onsubmit = async (e) => {
      e.preventDefault();
      const email = document.getElementById("email").value.trim().toLowerCase(), pw = document.getElementById("pw").value;
      if (!EMAIL_RE.test(email)) return fieldError(err, "Enter the email you signed up with.", "email");
      if (!pw) return fieldError(err, "Enter your password.", "pw");
      busy(true, "Unlocking…");
      try {
        await accountLogin(email, pw);
        if (S.data.email !== email) S.data = { email, name: email.split("@")[0] };
        enterApp(email);
        toast("Signed in");
      } catch (x) {
        busy(false, "Sign in");
        fieldError(err, x.status === 404 || x.status === 401 ? "That email and password don't match an account on this network." : netErrText(x));
      }
    };
    const kf = document.getElementById("kitFile");
    document.getElementById("useKit").onclick = () => kf.click();
    kf.onchange = async () => {
      const file = kf.files[0]; kf.value = ""; if (!file) return;
      busy(true, "Unlocking…");
      try {
        const kit = JSON.parse(await file.text());
        await accountLoginWithKit(kit);
        if (S.data.email !== kit.name) S.data = { email: kit.name, name: kit.name.split("@")[0] };
        enterApp(kit.name);
        notify("Signed in with your recovery kit", "Your files are unlocked on this device.", "ok", { os: false });
      } catch (x) { busy(false, "Sign in"); fieldError(err, x instanceof SyntaxError ? "That file isn't a recovery kit." : netErrText(x)); }
    };
  },
  details() {
    backBtn();
    const f = document.getElementById("f"), err = document.getElementById("err");
    const pb = document.getElementById("parentBox");
    $app.querySelectorAll('input[name="age"]').forEach((r) => r.onchange = () => { if (r.checked) pb.hidden = r.value !== "minor"; });
    f.onsubmit = async (e) => {
      e.preventDefault();
      const v = (id) => (document.getElementById(id)?.value || "").trim();
      const d = { name: v("name"), email: v("email").toLowerCase() };
      const fail = (m, id) => fieldError(err, m, id);
      if (S.kind === "company") {
        Object.assign(d, { company: v("company"), domain: v("domain").toLowerCase().replace(/^https?:\/\//, "").replace(/\/.*$/, "").replace(/^www\./, "") });
        if (!d.company) return fail("Enter your company name.", "company");
        if (!DOMAIN_RE.test(d.domain)) return fail("Enter a valid domain, like example.com.", "domain");
      }
      if (!d.name) return fail("Enter a name.", "name");
      if (!EMAIL_RE.test(d.email)) return fail("Enter a valid email address.", "email");
      if (S.kind === "company") {
        const ed = d.email.split("@")[1];
        if (FREE_MAIL.includes(ed)) return fail("Use your work email, not a personal one.", "email");
        if (ed !== d.domain && !ed.endsWith("." + d.domain)) return fail(`Your work email must end with @${d.domain}.`, "email");
        if (!document.getElementById("adult").checked) return fail("You must be 18 or older to create a company account.", "adult");
        d.age = "adult";
      } else {
        d.age = (f.querySelector('input[name="age"]:checked') || {}).value || "adult";
        if (d.age === "minor") {
          d.parentEmail = v("parent").toLowerCase();
          if (!EMAIL_RE.test(d.parentEmail)) return fail("Enter your parent or guardian's email.", "parent");
          if (d.parentEmail === d.email) return fail("Your parent or guardian needs to use their own email.", "parent");
        }
      }
      if (v("pw").length < 10) return fail("Password must be at least 10 characters.", "pw");
      if (!document.getElementById("terms").checked) return fail("Please agree to the Terms of service to continue.", "terms");
      d.news = document.getElementById("news").checked;
      d.consents = { terms: BUSINESS.updated, privacy: BUSINESS.updated, at: Date.now(), news: d.news };
      if (S.kind === "company") { go({ data: d, stage: "verifyEmail", code: newCode() }); return; } // demo: the code is on screen
      // Individuals get a real account on the network now. Only the derived auth key is sent; the password stays here.
      const btn = f.querySelector('button[type="submit"]');
      btn.disabled = true; btn.textContent = "Creating your keys…";
      try {
        if (S.net && S.net.name === accountName(d.email)) await accountLogin(d.email, v("pw"));
        else await accountSignup(d.email, v("pw"));
      } catch (x) {
        btn.disabled = false; btn.textContent = "Continue";
        if (x.code === "EXISTS") return fail("An account with this email already exists on this network. Go back and sign in instead.", "email");
        if (x.status === 401) return fail("You already started signing up with a different password. Use that one.", "pw");
        return fail(netErrText(x));
      }
      // Email check (CONTRACT-CHANGES #7): a real code from the network's mail server, or the honest reason there isn't one.
      S.data = d;
      let st = null;
      try { st = await emailStatus(); } catch { /* an older network without /api/users/me */ }
      if (!st || (!st.service && !st.required)) return afterEmail(false, "This network doesn't check email addresses.");
      let mail = { sent: false, why: "This network's mail server isn't set up yet, so it can't send your code." };
      if (st.service) {
        btn.textContent = "Sending your code…";
        try { const r = await emailStart(d.email); mail = { sent: true, at: Date.now(), wait: r.resend_after_s }; }
        catch (x) { mail = { sent: false, why: emailErrText(x) }; }
      }
      go({ data: d, stage: "verifyEmail", mail });
    };
  },
  verifyEmail() {
    backBtn();
    if (S.kind === "company") return bind.verifyEmailDemo();
    const inp = document.getElementById("code"), err = document.getElementById("err"), f = document.getElementById("f");
    const resend = document.getElementById("resend"), label = resend.textContent, m = S.mail || {};
    inp.focus();
    const left = m.at ? (m.wait || 60) - Math.floor((Date.now() - m.at) / 1000) : 0;
    if (left > 0) cooldownBtn(resend, left, label);
    resend.onclick = async () => {
      resend.disabled = true;
      try { const r = await emailStart(S.data.email); go({ mail: { sent: true, at: Date.now(), wait: r.resend_after_s } }); toast("New code sent. Older codes no longer work."); }
      catch (x) { resend.disabled = false; if (x.retry_after_s) cooldownBtn(resend, x.retry_after_s, label); fieldError(err, emailErrText(x)); }
    };
    document.getElementById("later").onclick = () => afterEmail(false);
    f.onsubmit = async (e) => {
      e.preventDefault();
      if (!inp.value.trim()) return fieldError(err, "Enter the code from the email.", "code");
      const btn = f.querySelector('button[type="submit"]');
      btn.disabled = true; btn.textContent = "Checking…";
      try { await emailVerify(inp.value); afterEmail(true); }
      catch (x) { btn.disabled = false; btn.textContent = "Verify email"; fieldError(err, emailErrText(x), "code"); }
    };
  },
  verifyEmailDemo() {
    const boxes = [...$app.querySelectorAll(".otp input")], err = document.getElementById("err");
    boxes[0].focus();
    boxes.forEach((b, i) => {
      b.oninput = () => { b.value = b.value.replace(/\D/g, ""); if (b.value && boxes[i + 1]) boxes[i + 1].focus(); };
      b.onkeydown = (e) => { if (e.key === "Backspace" && !b.value && boxes[i - 1]) boxes[i - 1].focus(); };
      b.onpaste = (e) => {
        const t = (e.clipboardData.getData("text") || "").replace(/\D/g, "").slice(0, 6);
        if (t.length) { e.preventDefault(); t.split("").forEach((c, j) => boxes[j] && (boxes[j].value = c)); boxes[Math.min(t.length, 5)].focus(); }
      };
    });
    document.getElementById("resend").onclick = () => { go({ code: newCode() }); toast("New demo code shown"); };
    document.getElementById("f").onsubmit = (e) => {
      e.preventDefault();
      const code = boxes.map((b) => b.value).join("");
      if (code !== S.code) { err.textContent = "That code doesn't match. Try again."; err.hidden = false; boxes.forEach((b) => b.value = ""); boxes[0].focus(); return; }
      if (S.kind === "company") go({ stage: "verifyDomain", txt: S.txt || Math.random().toString(36).slice(2, 14) });
      else if (S.data.age === "minor") { go({ stage: "parentConsent", parentCode: newCode() }); toast("Email verified. Now ask your parent or guardian."); }
      else { go({ stage: "done", page: "profile" }); toast("Email verified. Welcome!"); }
    };
  },
  parentConsent() {
    backBtn();
    const boxes = [...$app.querySelectorAll(".otp input")], err = document.getElementById("err");
    boxes[0].focus();
    boxes.forEach((b, i) => {
      b.oninput = () => { b.value = b.value.replace(/\D/g, ""); if (b.value && boxes[i + 1]) boxes[i + 1].focus(); };
      b.onkeydown = (e) => { if (e.key === "Backspace" && !b.value && boxes[i - 1]) boxes[i - 1].focus(); };
    });
    document.getElementById("f").onsubmit = (e) => {
      e.preventDefault();
      if (boxes.map((b) => b.value).join("") !== S.parentCode) return fieldError(err, "That code doesn't match the demo code shown above.");
      if (!document.getElementById("pok").checked) return fieldError(err, "Your parent or guardian needs to agree first.", "pok");
      S.data.parentConsent = { email: S.data.parentEmail, at: Date.now(), method: "email code" };
      delete S.parentCode;
      go({ stage: "done", page: "profile" }); toast("Consent recorded. Welcome!");
    };
  },
  verifyDomain() {
    backBtn();
    const btn = document.getElementById("check"), next = document.getElementById("next"),
      pill = document.getElementById("dstate"), res = document.getElementById("dres");
    btn.onclick = async () => {
      btn.disabled = true; btn.textContent = "Checking…"; pill.className = "pill"; pill.textContent = "Checking";
      const r = await checkDomain(S.data.domain);
      btn.disabled = false; btn.textContent = "Check again";
      if (r.exists) {
        pill.className = "pill ok"; pill.textContent = "✓ Exists";
        res.innerHTML = r.real ? `Found on the internet: resolves to <b>${esc(r.addrs.join(", "))}</b>.` : `<span>🧪 Browser preview: format looks valid, but a real DNS lookup only runs in the app.</span>`;
        next.disabled = false; next.className = "btn";
      } else {
        pill.className = "pill warn"; pill.textContent = "✗ Not found";
        res.textContent = r.error || "We couldn't find this domain. Check the spelling, or check your internet connection.";
        next.disabled = true;
      }
    };
    next.onclick = () => { go({ stage: "done" }); toast("Company account created"); };
  },
  done() {
    const so = document.getElementById("signout");
    if (so) so.onclick = signOut;
  },
};
function backBtn() { const b = $app.querySelector("[data-back]"); if (b) b.onclick = () => go({ stage: b.dataset.back }); }
function newCode() { return String(Math.floor(100000 + Math.random() * 900000)); }
function signOut() { if (DEMO_ON) return demoExit(); netForget(); try { localStorage.removeItem("bz-req"); } catch {} for (const k of Object.keys(S)) delete S[k]; Object.assign(S, { stage: "welcome", kind: null, data: {}, page: "profile" }); render(); }

async function checkDomain(domain) {
  if (tauri) {
    try { const addrs = await tauri.invoke("check_domain", { domain }); return { exists: addrs.length > 0, real: true, addrs }; }
    catch (e) { return { exists: false, real: true, error: String(e) }; }
  }
  await new Promise((r) => setTimeout(r, 700));
  return { exists: DOMAIN_RE.test(domain), real: false };
}

/* The signed-in individual app lives in user.js (loaded after this file). */
