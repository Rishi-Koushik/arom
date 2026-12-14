/* Echidna’s Source: legal pages, consent, data rights and accessibility helpers.
   ONE file shared by both apps. The canonical copy is bz-app/src/legal.js; copy it to bz-host/src/legal.js after editing.
   It loads BEFORE the app scripts and only defines things. The app calls them.
   Which app is running comes from <html data-app="requester|host">.

   ⚠ The policy texts are a plain-language DRAFT written for the prototype (Indian law: DPDP Act 2023,
   IT Act 2000 / IT Rules 2021, Consumer Protection (E-Commerce) Rules 2020). Have a lawyer review them before launch.
   Fill in every [bracketed] value in BUSINESS before showing this to real users. */

const APP_KIND = document.documentElement.dataset.app === "host" ? "host" : "requester";

/* ---------- business details: fill these in (bracketed values show a "to fill" tag in the UI) ---------- */
const BUSINESS = {
  brand: "Echidna’s Source",
  legalName: "[Registered business name]",
  entity: "[Company / LLP / sole proprietorship]",
  address: "[Registered address], Hyderabad, Telangana, India",
  supportEmail: "[support@your-domain]",
  privacyEmail: "[privacy@your-domain]",
  grievanceOfficer: "[Grievance Officer's name]",
  grievanceEmail: "[grievance@your-domain]",
  registration: "[CIN / LLPIN / GSTIN, if registered]",
  status: "Hackathon prototype built for Hack With Hyderabad 4.0. Not yet a commercial service.",
  replyDays: 30, // how fast you commit to answer data and grievance requests
  updated: "4 December 2026",
};
const tbd = (v) => /^\[.*\]/.test(v) || /\[[^\]]+\]/.test(v);
function bizVal(v) { return tbd(v) ? `<span class="tbd" title="Fill this in before launch">${legalEsc(v)}</span>` : legalEsc(v); }
function legalEsc(s) { return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])); }

/* ---------- what this app stores on the device (kept in sync with the cookie policy) ---------- */
const STORAGE_ITEMS = [
  { key: APP_KIND === "host" ? "bz-host" : "bz-req", cat: "essential", what: "Your account, settings and (in this prototype) simulated data, so you stay signed in", keep: "Until you sign out or delete your account" },
  { key: "bz-consent", cat: "essential", what: "Your choice on this banner, so we don't ask every time", keep: "12 months, then we ask again" },
  { key: "bz-requests", cat: "essential", what: "Reference numbers of data requests you sent from this device", keep: "Until you clear them" },
  { key: "bz-theme", cat: "preferences", what: "Your theme (light, dark, extra dark or a colour palette)", keep: "Until you change it or turn preferences off" },
  { key: "bz-tex", cat: "preferences", what: "Your background texture", keep: "Until you change it or turn preferences off" },
  ...(APP_KIND === "host" ? [
    { key: "bz-agent", cat: "essential", what: "The address of the host agent on this device that the app shows", keep: "Until you change it" },
    { key: "bz-server", cat: "essential", what: "The address of the network your host agent joined", keep: "Until you change it" },
    { key: "bz-project", cat: "essential", what: "Desktop app only: the folder with the Echidna’s Source programs it starts for you", keep: "Until you change it" },
  ] : [
    { key: "bz-locations", cat: "essential", what: "Which helper devices hold each of your files (no file contents or names), so you can still download them if our server is down", keep: "Until you sign out or delete your account" },
    { key: "bz-locations-since", cat: "essential", what: "A bookmark of the last network change this device has seen", keep: "Until you sign out" },
    { key: "bz-server", cat: "essential", what: "The address of the network you connect to, if you changed it", keep: "Until you change it back" },
    { key: "bz-project", cat: "essential", what: "Desktop app only: the folder with the Echidna’s Source programs it starts for you", keep: "Until you change it" },
    { key: "bz-net-pid", cat: "essential", what: "Desktop app only: the network this app started on this laptop, so it can stop it", keep: "Until it's stopped" },
    { key: "bz-net-auto", cat: "essential", what: "Desktop app only: that this laptop runs the network, so the app restarts it when it opens", keep: "Until you stop the network" },
    { key: "remember.bin", cat: "essential", what: "Desktop app only, when \"Stay signed in\" is on: your file keys (never your password), sealed by Windows for your user on this PC, in %LOCALAPPDATA%\\BackslashZero", keep: "Until you sign out or turn \"Stay signed in\" off" },
  ]),
];

/* ---------- consent ---------- */
const CONSENT_KEY = "bz-consent", CONSENT_V = 1;
function getConsent() {
  try {
    const c = JSON.parse(localStorage.getItem(CONSENT_KEY));
    if (!c || c.v !== CONSENT_V || Date.now() - c.at > 365 * 864e5) return null;
    return c;
  } catch { return null; }
}
function prefsAllowed() { const c = getConsent(); return !!(c && c.prefs); }
function setConsent(prefs) {
  try { localStorage.setItem(CONSENT_KEY, JSON.stringify({ v: CONSENT_V, prefs: !!prefs, at: Date.now() })); } catch { /* blocked storage: nothing is kept anyway */ }
  if (!prefs) { try { localStorage.removeItem("bz-theme"); localStorage.removeItem("bz-tex"); } catch { /* ignore */ } }
  const b = document.getElementById("consent"); if (b) { b.classList.add("out"); setTimeout(() => b.remove(), 250); }
}
/* Shown until the person chooses. "Essential only" and "Allow preferences" get equal weight, and there's no pre-ticked box. */
function showConsentBanner() {
  if (getConsent() || document.getElementById("consent")) return;
  const el = document.createElement("section");
  el.id = "consent"; el.className = "consent"; el.setAttribute("role", "region"); el.setAttribute("aria-label", "Storage on this device");
  el.innerHTML = `<div class="consent-t"><b>We don't track you.</b>
      <span>No ads, no analytics and no third-party cookies. This app keeps a few things on your device so it works, and can remember your theme if you allow it.
      <button type="button" class="linkbtn" data-legal="cookies">Cookie policy</button></span></div>
    <div class="consent-b">
      <button type="button" class="btn ghost sm" id="cEss">Essential only</button>
      <button type="button" class="btn ghost sm" id="cAll">Allow preferences</button>
      <button type="button" class="linkbtn" id="cMore">Choose</button>
    </div>`;
  document.body.appendChild(el);
  el.querySelector("#cEss").onclick = () => setConsent(false);
  el.querySelector("#cAll").onclick = () => setConsent(true);
  el.querySelector("#cMore").onclick = () => openCookieSettings();
  bindLegalLinks(el);
}
function openCookieSettings() {
  const c = getConsent();
  sheet("Cookies and storage", `
    <p class="muted" style="margin:0 0 14px">We use no cookies for tracking or advertising, and no third-party cookies at all. Here's everything this app keeps on your device.</p>
    <div class="list">
      <div class="li"><div style="flex:1"><b style="font-weight:600">Essential</b><div class="muted" style="font-size:13px">Keeps you signed in and remembers this choice. The app can't work without it.</div></div><span class="pill">Always on</span></div>
      <div class="li"><div style="flex:1"><b style="font-weight:600">Preferences</b><div class="muted" style="font-size:13px">Remembers your theme and background texture. Off means they reset each time you open the app.</div></div>
        <label class="sw"><input type="checkbox" id="cPrefs" ${c && c.prefs ? "checked" : ""} aria-label="Remember preferences"><span></span></label></div>
      <div class="li"><div style="flex:1"><b style="font-weight:600">Analytics and advertising</b><div class="muted" style="font-size:13px">We don't use any.</div></div><span class="pill">None</span></div>
    </div>
    <div style="display:flex;gap:10px;justify-content:flex-end;margin-top:16px;flex-wrap:wrap">
      <button class="btn ghost sm" data-legal="cookies">Read the cookie policy</button>
      <button class="btn sm" id="cSave">Save choice</button>
    </div>`, (b, close) => {
    b.querySelector("#cSave").onclick = () => { setConsent(b.querySelector("#cPrefs").checked); close(); if (typeof toast === "function") toast("Choice saved"); };
    bindLegalLinks(b);
  });
}

/* ---------- legal documents ---------- */
const LEGAL_TITLES = { privacy: "Privacy policy", terms: "Terms of service", cookies: "Cookie policy", business: "Business details" }; // no billing for now, so no refund policy
function draftNote() { return `<div class="note" style="margin-bottom:16px"><span>!</span><span><b>Draft.</b> ${legalEsc(BUSINESS.status)} This text must be reviewed by a lawyer before real users rely on it. Last updated ${BUSINESS.updated}.</span></div>`; }
function businessBlock() {
  return `<div class="list biz">
    <div class="li"><span class="k">Service</span><span class="v">${legalEsc(BUSINESS.brand)}${APP_KIND === "host" ? " Host" : ""}</span></div>
    <div class="li"><span class="k">Operated by</span><span class="v">${bizVal(BUSINESS.legalName)} · ${bizVal(BUSINESS.entity)}</span></div>
    <div class="li"><span class="k">Address</span><span class="v">${bizVal(BUSINESS.address)}</span></div>
    <div class="li"><span class="k">Registration</span><span class="v">${bizVal(BUSINESS.registration)}</span></div>
    <div class="li"><span class="k">Support</span><span class="v">${bizVal(BUSINESS.supportEmail)}</span></div>
    <div class="li"><span class="k">Privacy</span><span class="v">${bizVal(BUSINESS.privacyEmail)}</span></div>
    <div class="li"><span class="k">Grievance Officer</span><span class="v">${bizVal(BUSINESS.grievanceOfficer)} · ${bizVal(BUSINESS.grievanceEmail)}</span></div>
    <div class="li"><span class="k">Status</span><span class="v">${legalEsc(BUSINESS.status)}</span></div>
  </div>`;
}
function tableHtml(head, rows) {
  return `<div class="ltable" role="region" aria-label="${legalEsc(head[0])} table" tabindex="0"><table><thead><tr>${head.map((h) => `<th scope="col">${h}</th>`).join("")}</tr></thead>
    <tbody>${rows.map((r) => `<tr>${r.map((c, i) => i ? `<td>${c}</td>` : `<th scope="row">${c}</th>`).join("")}</tr>`).join("")}</tbody></table></div>`;
}

function docPrivacy() {
  const host = APP_KIND === "host";
  const rows = host ? [
    ["Name or nickname", "Shown to the network as the owner of this device", "Until you leave the network"],
    ["Device name, type, space offered", "To place pieces on your device and check them", "Until you leave the network"],
    ["Your usual hours", "To pick hosts whose hours fit together", "Until you change them or leave"],
    ["Heartbeats, spot-check results, reputation", "To make sure pieces are kept safely", "12 months, then summarised"],
    ["Your device's internet address", "Seen by the network's server while this device is connected, like any website sees it", "Not stored"],
  ] : [
    ["Name you choose", "To greet you in the app", "Until you delete your account"],
    ["Email", "Sign-in, codes, security and service emails", "Until you delete your account"],
    ["Age confirmation (18+ yes/no)", "To get a parent's consent for anyone under 18", "Until you delete your account"],
    ["Parent or guardian's email (under 18 only)", "To ask for and record their consent", "Until the account is deleted or the user turns 18"],
    ["Encrypted files and their size", "To store them with hosts. We can't read them", "Until you delete them (trash: 30 days)"],
    ["Where each copy is kept", "So you can get your files back", "As long as the file exists"],
  ];
  return `${draftNote()}
  <h4>1. Who we are</h4>
  <p>${legalEsc(BUSINESS.brand)} is run by ${bizVal(BUSINESS.legalName)}, ${bizVal(BUSINESS.address)}. Under India's Digital Personal Data Protection Act, 2023 (DPDP Act) we are the <i>Data Fiduciary</i> for the data below.</p>
  <h4>2. What we collect, why, and for how long</h4>
  <p>We only collect what the service needs. We don't ask for your ${APP_KIND === "host" ? "email, " : ""}phone number, address, date of birth, contacts, location or ID documents.</p>
  ${tableHtml(["Data", "Why we need it", "How long we keep it"], rows)}
  <h4>3. What we never see</h4>
  <ul>
    ${host ? `<li><b>What's inside the pieces you keep.</b> They're encrypted on the owner's device before they reach you, and only the owner has the key.</li>
    <li><b>Anything else on your device.</b> The app only reads and writes the folder you chose (on a phone, the app's own storage).</li>`
    : `<li><b>Your password.</b> Your device turns it into keys. We only receive a one-way check value, so we can't read or reset your password.</li>
    <li><b>Your files or their real names.</b> They're encrypted on your device (AES-256-GCM) before they leave it. Hosts and our servers only hold encrypted copies.</li>`}
  </ul>
  <h4>4. Who we share data with</h4>
  <ul>
    ${host ? `<li><b>People who store files</b> never see your name. The network may show them your device name and its hours.</li>`
      : `<li><b>Hosts</b> keep encrypted pieces of your files. They never get your name, email or anything readable.</li>`}
    <li><b>Cloud hosting:</b> the network itself runs on a rented cloud server (Oracle Cloud). It holds the records above and, like any host, only encrypted copies.</li>
    ${host ? "" : `<li><b>An email provider</b>, for sign-in codes. We'll name it here before we start using it.</li>`}
    <li><b>Authorities</b>, only when Indian law requires it.</li>
    <li>We <b>don't sell</b> your data, and we don't use it for advertising.</li>
  </ul>
  <h4>5. Third-party software</h4>
  <p>The app has no analytics, advertising, crash-reporting or tracking SDKs, and loads nothing from other websites. It's built with open-source parts (Tauri, serde) that don't send data anywhere. See the third-party audit in the project files.</p>
  <h4>6. Children</h4>
  ${host ? `<p>You must be 18 or older to host.</p>`
    : `<p>If you're under 18, a parent or guardian must agree before you can use the service. We email them a code and record their consent. We don't track children or show them ads, and we don't build profiles of anyone.</p>`}
  <h4>7. Your rights</h4>
  <p>Under the DPDP Act you can:</p>
  <ul>
    <li>ask what data we hold about you, and get a copy (<b>Download my data</b> in the app does this instantly);</li>
    <li>correct or update it;</li>
    <li>have it deleted (${host ? "<b>Leave the network</b> or <b>Leave and reset this app</b> in Account" : "<b>Delete account</b> in the app, or a <b>data request</b> if you can't sign in"});</li>
    <li>withdraw consent at any time, as easily as you gave it;</li>
    <li>name someone to act for you if you die or can't act yourself;</li>
    <li>complain to our Grievance Officer, and then to the Data Protection Board of India.</li>
  </ul>
  <p>We reply within ${BUSINESS.replyDays} days.</p>
  <h4>8. Security</h4>
  <p>Data is encrypted on your device before it's sent. Our team can only reach the servers with individual accounts. If a breach affects you, we'll tell you and the Data Protection Board as the law requires.</p>
  <h4>9. Emails</h4>
  <p>${host ? "The host app doesn't use email." : "We send security and account emails (like sign-in codes) because the service needs them. Everything else is optional, and every such email has a one-click unsubscribe link."}</p>
  <h4>10. Changes</h4>
  <p>If we change this policy in a way that matters, we'll tell you in the app${host ? "" : " and by email"} before the change takes effect.</p>
  <h4>11. Contact and grievances</h4>
  ${businessBlock()}`;
}

function docTerms() {
  const host = APP_KIND === "host";
  return `${draftNote()}
  <h4>1. The agreement</h4>
  <p>These terms are between you and ${bizVal(BUSINESS.legalName)}. By ${host ? "setting up hosting" : "creating an account"} you agree to them. ${host ? "You must be 18 or older to host." : "If you're under 18, your parent or guardian must agree too."}</p>
  <h4>2. What the service is</h4>
  ${host ? `<p>You lend spare disk space on your device. The network places encrypted pieces of other people's files on it during the hours you choose. We check them with spot-checks. Hosting isn't paid for now.</p>`
    : `<p>We encrypt your files on your device and keep them on hosts whose devices are on (currently one copy of each file). We check the copies regularly; when a file has more than one copy, lost ones are rebuilt.</p>
       <p><b>What we don't promise:</b> that every file is reachable every minute. If the host holding a file is offline, you'll have to wait until it's back. While this is a prototype, don't keep your only copy of important files here.</p>`}
  <h4>3. ${host ? "Your device" : "Your account"}</h4>
  ${host ? `<ul><li>Only host on a device you own or are allowed to use for this.</li><li>Tell us at ${bizVal(BUSINESS.supportEmail)} if you think someone else is hosting as you.</li></ul>`
    : `<ul><li>Use a real email you can read.</li><li>Keep your password and recovery kit safe. We can't reset your password or recover your files without them.</li><li>Tell us at ${bizVal(BUSINESS.supportEmail)} if you think someone else is using your account.</li></ul>`}
  <h4>4. Acceptable use</h4>
  <ul><li>Don't store or share anything illegal, including child sexual abuse material, malware meant to harm others, or content that infringes someone's rights.</li>
    <li>Don't try to break the encryption, read other people's data, or cheat spot-checks.</li>
    ${host ? `<li>Don't change or delete files in your pieces folder. Leave the network through the app.</li>` : ""}</ul>
  <h4>5. ${host ? "No pay for now" : "Price"}</h4>
  ${host ? `<p>Hosting isn't paid for now: there's no billing yet. If that changes, we'll ask you to agree to new terms first.</p>`
    : `<p>The service is free for now: there's no billing yet. If that changes, we'll tell you in the app and by email first, and nothing is ever charged without your agreement.</p>`}
  <h4>6. Ending</h4>
  <p>${host ? "You can leave at any time. We move your pieces to other hosts first, then remove them from your device." : "You can delete your account at any time from the app. Deleting removes every copy from every host."} We may suspend accounts that break these terms, and we'll tell you why.</p>
  <h4>7. Liability</h4>
  <p>We take reasonable care, but the service is provided as it is during the prototype. Nothing in these terms limits your rights under the Consumer Protection Act, 2019.</p>
  <h4>8. Law and disputes</h4>
  <p>Indian law applies. Contact our Grievance Officer first. Courts in Hyderabad, Telangana have jurisdiction.</p>
  <h4>9. Contact</h4>
  ${businessBlock()}`;
}

function docCookies() {
  return `${draftNote()}
  <p>${legalEsc(BUSINESS.brand)} doesn't use cookies for advertising, analytics or tracking, and loads no third-party cookies. The app keeps a few items in your device's local storage. This is the complete list:</p>
  ${tableHtml(["Name", "Type", "What it's for", "How long"], STORAGE_ITEMS.map((s) => [`<code>${s.key}</code>`, s.cat === "essential" ? "Essential" : "Preferences (optional)", legalEsc(s.what), legalEsc(s.keep)]))}
  <p><b>Essential</b> items are needed for the app to work, so they don't need consent. <b>Preferences</b> are only kept if you allow them. Change your choice any time under ${APP_KIND === "host" ? "Account" : "Profile"} → Privacy & data → Cookies and storage.</p>
  ${businessBlock()}`;
}
const DOCS = { privacy: docPrivacy, terms: docTerms, cookies: docCookies, business: () => businessBlock() };
function openLegal(kind) { sheet(LEGAL_TITLES[kind], `<article class="legal">${DOCS[kind]()}</article>`, (b) => bindLegalLinks(b), { wide: true }); }
function legalFooter() {
  return `<nav class="legal-foot" aria-label="Legal">${["privacy", "terms", "cookies", "business"].map((k) => `<button type="button" class="linkbtn" data-legal="${k}">${LEGAL_TITLES[k]}</button>`).join("")}${APP_KIND === "host" ? "" : `<button type="button" class="linkbtn" data-legal="request">Data request</button>`}</nav>`;
}
function bindLegalLinks(root) {
  (root || document).querySelectorAll("[data-legal]").forEach((b) => b.onclick = (e) => {
    e.preventDefault();
    const k = b.dataset.legal;
    if (k === "request") openDataRequest(); else if (k === "cookieSettings") openCookieSettings(); else openLegal(k);
  });
}

/* ---------- data rights ---------- */
function readRequests() { try { return JSON.parse(localStorage.getItem("bz-requests")) || []; } catch { return []; } }
/* For people who can't (or don't want to) use the in-app buttons: access, correction, deletion, consent withdrawal, nominee, grievance. */
function openDataRequest(prefill = {}) {
  const types = [["access", "Get a copy of my data"], ["correct", "Correct my data"], ["delete", "Delete my account and data"], ["withdraw", "Withdraw my consent"], ["nominate", "Name someone to act for me"], ["grievance", "Make a complaint"]];
  let code = "";
  sheet("Data request", `
    <p class="muted" style="margin:0 0 14px">Use this if you can't sign in, are a parent or guardian, or would rather ask us directly. We check it's really you by email, then reply within ${BUSINESS.replyDays} days.</p>
    <form id="drf" novalidate style="display:grid;gap:14px">
      <fieldset class="field radios"><legend>What would you like?</legend>
        ${types.map(([v, l], i) => `<label><input type="radio" name="drt" value="${v}" ${(prefill.type || "access") === v ? "checked" : ""}> ${l}</label>`).join("")}
      </fieldset>
      <div class="field"><label for="dre">Your account email</label><input id="dre" type="email" required autocomplete="email" value="${legalEsc(prefill.email || "")}" aria-describedby="drerr"></div>
      <div class="field"><label for="drd">Details (optional)</label><textarea id="drd" rows="3" maxlength="1000" placeholder="Anything that helps us, like what to correct"></textarea></div>
      <p class="field err" id="drerr" role="alert" hidden></p>
      <button class="btn" type="submit">Send request</button>
      <p class="muted" style="font-size:12.5px;margin:0">We only use this email to answer your request.</p>
    </form>
    <div id="drv" hidden></div>`, (b, close) => {
    const f = b.querySelector("#drf"), err = b.querySelector("#drerr");
    f.onsubmit = (e) => {
      e.preventDefault();
      const email = b.querySelector("#dre").value.trim().toLowerCase();
      if (!/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(email)) { err.textContent = "Enter the email address on your account."; err.hidden = false; b.querySelector("#dre").setAttribute("aria-invalid", "true"); b.querySelector("#dre").focus(); return; }
      const type = f.querySelector('input[name="drt"]:checked').value, details = b.querySelector("#drd").value.trim();
      code = String(Math.floor(100000 + Math.random() * 900000));
      f.hidden = true;
      const v = b.querySelector("#drv"); v.hidden = false;
      v.innerHTML = `<p style="margin:0 0 12px">We sent a 6-digit code to <b>${legalEsc(email)}</b>. Enter it to confirm the request.</p>
        <div class="field"><label for="drc">Code</label><input id="drc" inputmode="numeric" maxlength="6" autocomplete="one-time-code"></div>
        <div class="note" style="margin:12px 0"><span>🧪</span><span><b>Demo:</b> no mail server yet. Your code is <b>${code}</b>.</span></div>
        <p class="field err" id="drcerr" role="alert" hidden></p>
        <button class="btn" id="drok" style="width:100%">Confirm request</button>`;
      const inp = v.querySelector("#drc"); inp.focus();
      v.querySelector("#drok").onclick = () => {
        if (inp.value.trim() !== code) { const ce = v.querySelector("#drcerr"); ce.textContent = "That code doesn't match."; ce.hidden = false; inp.setAttribute("aria-invalid", "true"); return; }
        const ref = "DR-" + Date.now().toString(36).toUpperCase().slice(-6);
        const list = readRequests(); list.unshift({ ref, type, email, details: details.slice(0, 200), at: Date.now(), app: APP_KIND });
        try { localStorage.setItem("bz-requests", JSON.stringify(list.slice(0, 20))); } catch { /* ignore */ }
        v.innerHTML = `<div class="note ok" style="margin-bottom:12px"><span>✓</span><span>Request <b>${ref}</b> received. We'll reply to ${legalEsc(email)} within ${BUSINESS.replyDays} days.</span></div>
          <p class="muted" style="font-size:13px">🧪 Prototype: the request is saved on this device only. At launch it goes to ${bizVal(BUSINESS.privacyEmail)}.</p>
          <button class="btn ghost sm" id="drdone">Done</button>`;
        v.querySelector("#drdone").onclick = close;
      };
    };
  });
}
/* Download everything the app holds about you, as JSON. Secrets (PIN hash, recovery words, codes) are left out on purpose. */
function exportMyData(state, extra = {}) {
  const strip = (o) => JSON.parse(JSON.stringify(o, (k, v) => (["pinHash", "recoveryWords", "code", "pinResetCode", "parentCode", "txt"].includes(k) ? undefined : v)));
  const out = {
    about: `Everything ${BUSINESS.brand}${APP_KIND === "host" ? " Host" : ""} holds about you on this device. At launch this also includes what our servers hold.`,
    exported_at: new Date().toISOString(),
    app: APP_KIND,
    account: strip(state.data || {}),
    ...strip(extra),
    consent: getConsent(),
    data_requests: readRequests(),
  };
  const name = `${APP_KIND === "host" ? "echidnas-source" : "clear-sky"}-my-data.json`, text = JSON.stringify(out, null, 2);
  // Android's web view can't save a download by itself: the app's own bridge puts it in Downloads
  const bridge = window.EchidnaHost || window.ClearSkyFiles;
  if (bridge && bridge.saveText) { const where = bridge.saveText(name, "application/json", text); return where ? "Saved to " + where : "Couldn't save the file"; }
  const blob = new Blob([text], { type: "application/json" });
  const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = name;
  document.body.appendChild(a); a.click(); setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
  return "";
}

/* ---------- email preferences (each optional email carries an unsubscribe link: see /emails) ---------- */
const EMAIL_CATS = APP_KIND === "host" ? [
  ["security", "Security and account", "Sign-in codes, password and account changes", true],
  ["alerts", "Hosting alerts", "Failed spot-checks, pieces moved away, suspension"],
  ["summary", "Monthly summary", "Uptime and spot-checks for the month"],
  ["news", "Product news", "New features, at most once a month"],
] : [
  ["security", "Security and account", "Sign-in codes, password and account changes", true],
  ["alerts", "File alerts", "A copy was lost and rebuilt, or files aren't covered for 24 hours"],
  ["summary", "Monthly summary", "Storage used and checks passed"],
  ["news", "Product news", "New features, at most once a month"],
];
function defaultEmailPrefs() { return { alerts: true, summary: false, news: false }; }
function openEmailPrefs(prefs, onSave) {
  sheet("Email preferences", `
    <p class="muted" style="margin:0 0 14px">Choose what we email you. Every optional email has a one-click unsubscribe link at the bottom.</p>
    <div class="list">${EMAIL_CATS.map(([id, t, s, locked]) => `
      <div class="li"><div style="flex:1"><b style="font-weight:500">${t}</b><div class="muted" style="font-size:13px">${s}${locked ? " · needed to keep your account safe" : ""}</div></div>
      ${locked ? `<span class="pill">Always on</span>` : `<label class="sw"><input type="checkbox" data-ep="${id}" ${prefs[id] ? "checked" : ""} aria-label="${t}"><span></span></label>`}</div>`).join("")}
    </div>
    <div style="display:flex;gap:10px;justify-content:space-between;margin-top:16px;flex-wrap:wrap">
      <button class="btn ghost sm" id="epNone">Unsubscribe from all optional emails</button>
      <button class="btn sm" id="epSave">Save</button>
    </div>`, (b, close) => {
    b.querySelector("#epNone").onclick = () => b.querySelectorAll("[data-ep]").forEach((x) => x.checked = false);
    b.querySelector("#epSave").onclick = () => {
      const next = { ...prefs }; b.querySelectorAll("[data-ep]").forEach((x) => next[x.dataset.ep] = x.checked);
      onSave(next); close(); if (typeof toast === "function") toast("Email preferences saved");
    };
  });
}

/* ---------- accessibility helpers ---------- */
/* Keep Tab inside an open dialog, and put focus back where it was when it closes. */
function trapFocus(dialog) {
  const before = document.activeElement;
  const sel = 'a[href], button:not([disabled]), input:not([disabled]):not([type="hidden"]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"]), summary';
  const onKey = (e) => {
    if (e.key !== "Tab") return;
    const items = [...dialog.querySelectorAll(sel)].filter((el) => el.offsetParent !== null || el === document.activeElement);
    if (!items.length) return;
    const first = items[0], last = items[items.length - 1];
    if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
    else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
  };
  dialog.addEventListener("keydown", onKey);
  return () => { dialog.removeEventListener("keydown", onKey); if (before && before.isConnected && typeof before.focus === "function") before.focus(); };
}
/* After each render: decorative icons are hidden from screen readers; icon-only buttons must have a name. */
function a11yPass(root = document) {
  root.querySelectorAll("svg:not([role]):not([aria-hidden])").forEach((s) => { s.setAttribute("aria-hidden", "true"); s.setAttribute("focusable", "false"); });
  root.querySelectorAll(".logo:not([aria-hidden])").forEach((l) => l.setAttribute("aria-hidden", "true"));
  root.querySelectorAll("[role='button'][tabindex='0']").forEach((el) => {
    if (!el.onkeydown) el.onkeydown = (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); el.click(); } };
  });
  root.querySelectorAll(".field input, .field select, .field textarea").forEach((inp) => {
    if (inp.required) inp.setAttribute("aria-required", "true");
  });
}
/* Show the form error next to the field and tell assistive tech which field is wrong. */
function fieldError(errEl, msg, inputId) {
  errEl.textContent = msg; errEl.hidden = false; errEl.setAttribute("role", "alert");
  document.querySelectorAll("[aria-invalid='true']").forEach((x) => x.removeAttribute("aria-invalid"));
  const inp = inputId && document.getElementById(inputId);
  if (inp) { inp.setAttribute("aria-invalid", "true"); inp.setAttribute("aria-describedby", errEl.id); inp.focus(); }
}
