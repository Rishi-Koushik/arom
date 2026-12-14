/* Clear Sky on a phone with no network.
   - offlineGate(): on launch, checks the network address first. If nothing answers, it shows a screen where you
     can type another http:// address, try again, or explore a demo.
   - Demo mode: a separate account kept only on this phone ("bz-req-demo"), with sample files and 6 pretend
     helpers. Nothing is sent anywhere: the network calls from api.js are replaced below while it runs.
     The real account ("bz-req") is not touched; leaving the demo deletes the demo account. */

const IS_PHONE_APP = IS_ANDROID || document.documentElement.classList.contains("phone");

async function netAnswers(base, ms = 4000) {
  try { const r = await fetch(base.replace(/\/+$/, "") + "/api/clock", { signal: AbortSignal.timeout(ms) }); return r.ok; } catch { return false; }
}

function offlineShell(inner) {
  return `<div class="onb lock"><div class="onb-card enter" style="max-width:420px">${inner}</div></div>`;
}
function offlineGate(boot) {
  $app.innerHTML = offlineShell(`<div class="lock-ic">${I.globe}</div>
    <h1 id="main" tabindex="-1" style="font-size:24px;text-align:center">Connecting…</h1>
    <p class="lede" style="text-align:center;margin:0">Looking for the Clear Sky network at <b>${esc(netServer())}</b></p>`);
  netAnswers(netServer()).then((ok) => (ok ? boot() : offlineScreen(boot)));
}

function offlineScreen(boot) {
  const signedIn = S.stage === "done" && S.net && S.net.token;
  $app.innerHTML = offlineShell(`<div class="lock-ic">${I.globe}</div>
    <h1 id="main" tabindex="-1" style="font-size:24px;text-align:center">Can't reach the Clear Sky network</h1>
    <p class="lede" style="text-align:center;margin-bottom:16px">Nothing answered at <b>${esc(netServer())}</b>. Check your internet connection, or enter another address.</p>
    <form id="offForm" novalidate style="display:grid;gap:12px">
      <div class="field"><label for="offUrl">Network address</label><input id="offUrl" type="url" inputmode="url" value="${esc(netServer())}" placeholder="https://129-203-105-94.sslip.io" autocapitalize="off" autocomplete="off" spellcheck="false"></div>
      <div class="field err" id="offErr" hidden></div>
      <button class="btn" type="submit" id="offGo">Connect</button>
    </form>
    <div style="display:grid;gap:10px;margin-top:10px">
      <button class="btn ghost" type="button" id="offDemo">Explore the demo</button>
      ${signedIn ? `<button class="btn ghost" type="button" id="offCont">Continue offline</button>` : ""}
    </div>
    <p class="muted" style="font-size:12.5px;text-align:center;margin:14px 0 0">The demo runs only on this phone, with sample files and pretend helpers. Nothing is uploaded.</p>`);
  const f = document.getElementById("offForm"), err = document.getElementById("offErr"), go = document.getElementById("offGo");
  f.onsubmit = async (e) => {
    e.preventDefault();
    let url = document.getElementById("offUrl").value.trim();
    // "192.168.1.20:8000" (a port) means a LAN network over http; a bare name like "129-203-105-94.sslip.io" is https
    if (url && !/^https?:\/\//i.test(url)) url = (/:\d+\/?$/.test(url) ? "http://" : "https://") + url;
    try { url = setNetServer(url); } catch (x) { fieldError(err, x.message, "offUrl"); return; }
    go.disabled = true; go.textContent = "Connecting…"; err.hidden = true;
    if (await netAnswers(url)) { toast("Connected to " + url); boot(); return; }
    go.disabled = false; go.textContent = "Connect";
    fieldError(err, `Nothing answered at ${url}. Check the address and your internet connection.`, "offUrl");
  };
  document.getElementById("offDemo").onclick = demoEnter;
  const c = document.getElementById("offCont"); if (c) c.onclick = boot;
}

/* ---------- demo mode ---------- */
const DEMO_HOSTS = [
  ["d1", "Asha's laptop", "laptop", "09:00", "18:00"], ["d2", "Ravi's desktop", "desktop", "17:00", "02:00"], ["d3", "Meera's phone", "phone", "00:00", "09:00"],
  ["d4", "Lab PC 4", "desktop", "08:00", "20:00"], ["d5", "Kiran's laptop", "laptop", "20:00", "08:00"], ["d6", "Dev's phone", "phone", "22:00", "07:00"],
];
function demoHourNow() {
  const p = Object.fromEntries(new Intl.DateTimeFormat("en-GB", { timeZone: "Asia/Kolkata", hour: "2-digit", minute: "2-digit", hourCycle: "h23" }).formatToParts(new Date()).map((x) => [x.type, x.value]));
  return +p.hour + +p.minute / 60;
}
function demoInside(h, s, e) { const a = +s.slice(0, 2), b = +e.slice(0, 2); return a < b ? h >= a && h < b : h >= a || h < b; }
function demoProviders() {
  const h = demoHourNow();
  return Object.fromEntries(DEMO_HOSTS.map(([id, name, type, s, e], i) => {
    const on = demoInside(h, s, e);
    return [id, { provider_id: id, name, device_type: type, online_now: on, scheduled_now: on, schedule_label: `${s}–${e} every day`,
      schedule: { windows: [{ start: s, end: e, days: ["*"] }] }, audits_ok: 140 + i * 37, audits_fail: i === 4 ? 1 : 0 }];
  }));
}
function demoHolders(i) {
  const ids = i % 2 ? ["d4", "d5", "d6"] : ["d1", "d2", "d3"];
  return ids.map((id) => { const p = NET.providers[id] || {}; return { id, name: p.name, type: p.device_type, rs: "stored", st: "active", sched: !!p.online_now }; });
}
function demoApply(f, i) {
  f.net = true; f.status = "stored"; f.copies = 3; f.holders = demoHolders(i);
  f.onlineCopies = f.holders.filter((h) => h.sched).length;
}

function demoEnter() {
  try { localStorage.setItem("bz-demo", "1"); localStorage.removeItem("bz-req-demo"); } catch { toast("This phone's storage is blocked, so the demo can't start"); return; }
  DEMO_ON = true;
  for (const k of Object.keys(S)) delete S[k];
  NET.providers = demoProviders();
  const DAYMS = 864e5, files = SAMPLE_FILES.map(([name, size, d], i) => { const f = { id: "demo" + i, name, size, at: Date.now() - d * DAYMS, cat: catOf(name), trashed: 0 }; demoApply(f, i); return f; });
  Object.assign(S, {
    stage: "done", kind: "individual", page: "home", demo: true,
    data: { name: "Demo user", email: "demo@example.com", age: "adult" },
    net: { name: "demo", token: "demo" },
    files, cfg: { plan: "pro" },
    notifs: [{ id: uid(), t: "Welcome to the Clear Sky demo", b: "Sample files and pretend helpers, kept only on this phone. Upload, download, delete and verify all work here.", at: Date.now(), read: false, k: "acc" }],
    activity: [
      { t: "Goa trip (412 photos).zip is kept as 3 copies", k: "ok", at: Date.now() - 36e5 },
      { t: "A lost copy of Convocation.mp4 was rebuilt on Lab PC 4", k: "acc", at: Date.now() - 5 * 36e5 },
      { t: "A copy of Resume_2026.docx was stored on Meera's phone", k: "ok", at: Date.now() - 26 * 36e5 },
    ],
  });
  demoPatch();
  save(); render(); toast("Demo mode: nothing leaves this phone");
}
function demoExit() {
  try { localStorage.removeItem("bz-demo"); localStorage.removeItem("bz-req-demo"); } catch { /* fine */ }
  location.reload(); // the real account (if any) and the network check come back fresh
}

const DEMO_BLOBS = {}; // files uploaded during the demo, kept in memory only
function demoPatch() {
  NET.encKey = { demo: true }; NET.online = true; NET.providers = demoProviders();
  NET.clock = { sim_now: new Date().toISOString(), speed: 1, fetchedAt: Date.now() };
  refreshProviders = async () => { NET.providers = demoProviders(); };
  syncFiles = async () => { S.files.filter((f) => f.net).forEach((f, i) => demoApply(f, i)); save(); return true; };
  catchUp = async () => {};
  netStartEvents = () => {};
  netStopEvents = () => {};
  rememberSave = () => {};
  // Email checks (CONTRACT-CHANGES #7) never run in the demo: nothing leaves this phone.
  emailStatus = async () => null;
  emailStart = emailVerify = async () => { throw new NetError(0, "DEMO", "The demo never sends emails."); };
  deleteReal = async (fid) => { delete DEMO_BLOBS[fid]; S.files = S.files.filter((f) => f.id !== fid); save(); };
  verifyReal = async (fid) => {
    await new Promise((r) => setTimeout(r, 350));
    const f = S.files.find((x) => x.id === fid) || {};
    return { holders: (f.holders || []).map((h) => ({ provider_id: h.id, result: "pass" })), receiptOk: true };
  };
  uploadReal = (file, { onProgress = () => {}, setAbort = () => {} } = {}) => new Promise((ok, fail) => {
    let p = 0, stop = false; const fid = "demo" + uid();
    setAbort(() => { stop = true; const e = new Error("Cancelled"); e.name = "AbortError"; fail(e); });
    const tick = () => {
      if (stop) return;
      p = Math.min(1, p + 0.08); onProgress(p, p < 0.2 ? "lock" : "send");
      if (p < 1) return setTimeout(tick, 120);
      DEMO_BLOBS[fid] = file;
      const n = S.files.filter((x) => x.net).length, f = {}; demoApply(f, n);
      ok({ fid, size: file.size, info: { status: "stored", good_copies: 3, online_copies_now: f.onlineCopies,
        holders: f.holders.map((h) => ({ provider_id: h.id, name: h.name, device_type: h.type, replica_status: "stored", status: "active", scheduled_now: h.sched })) } });
    };
    tick();
  });
  downloadReal = async (fid, { onProgress = () => {}, signal } = {}) => {
    for (let p = 0.1; p <= 1; p += 0.15) { if (signal && signal.aborted) { const e = new Error("Cancelled"); e.name = "AbortError"; throw e; } onProgress(Math.min(1, p)); await new Promise((r) => setTimeout(r, 90)); }
    const f = S.files.find((x) => x.id === fid) || {}, via = ((f.holders || []).find((h) => h.sched) || (f.holders || [])[0] || {}).name || "a helper";
    const blob = DEMO_BLOBS[fid] || new Blob([`This is a sample file from the Clear Sky demo.\n\nThe real "${f.name}" would be unlocked here from one of its 3 copies.\n`], { type: "text/plain" });
    return { blob, name: DEMO_BLOBS[fid] ? f.name : (f.name || "sample") + ".txt", via };
  };
}

/* the strip at the top while the demo runs */
function demoMark() {
  if (!DEMO_ON || S.stage !== "done" || document.getElementById("demoMark")) return;
  document.body.insertAdjacentHTML("beforeend", `<div id="demoMark" class="demo-mark" role="status"><span>Demo</span><button type="button" class="linkbtn" id="demoLeave" aria-label="Leave the demo and connect to a network">Connect</button></div>`);
  document.getElementById("demoLeave").onclick = demoExit;
}

if (DEMO_ON) demoPatch();
