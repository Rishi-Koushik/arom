/* Echidna’s Source: the real host on this device.
   - Laptop/desktop: the host agent is `python -m provider` (Project1), started by this app with no console window
     (backend.rs). This page reads its /health through Rust and the network's /api/providers entry for this host.
   - Phone: there's no Python, so the same agent is built into the app (HostAgent.kt) and runs as a foreground
     service with its own notification. This page reaches it through window.EchidnaHost (HostBridge.kt).
   Either way the host reaches the network through the network's relay (CONTRACT-CHANGES #11): every connection goes
   out from this device, so it hosts from any Wi-Fi, a phone hotspot or mobile data. Nothing has to be on the same
   Wi-Fi as anything else, and no port is opened on this device.
   The host token never reaches this page: Rust reads it from provider.json on the desktop, and the phone's agent
   keeps it to itself. The network key (only needed the first time a device joins) is passed straight through to
   the agent and never saved. */

const LINK_DEFAULT_AGENT = "http://127.0.0.1:9001";
const LINK_DEFAULT_SERVER = "https://129-203-105-94.sslip.io"; // the public network on Oracle Cloud (ORACLE-SETUP.md)
const PHONE = !!window.EchidnaHost;
const PHONE_AGENT = "phone"; // S.link.agent on a phone: the agent built into this app
/* LV: live view. health = the agent's last /health (the source of truth for status and numbers),
   agentAt = which agent answered, auto/autoErr = the app starting the agent itself. */
const LV = { health: null, prov: null, err: "", netErr: false, at: 0, timer: null, firstHl: true, firstP: true, auto: "", autoErr: "", busy: false, pollP: null, agentAt: "", okLogAt: 0 };
const POLL_MS = 3000;
const pause = (ms) => new Promise((r) => setTimeout(r, ms));

const linkClean = (u) => String(u || "").trim().replace(/\/+$/, "");
const linkUrlOk = (u) => /^https?:\/\/[^\s/]+(:\d+)?$/i.test(u);
const isLoopback = (u) => /^http:\/\/(127\.0\.0\.1|localhost):\d+$/i.test(linkClean(u));

async function linkGet(url) {
  const ctrl = new AbortController(), t = setTimeout(() => ctrl.abort(), 6000);
  try {
    const r = await fetch(url, { signal: ctrl.signal, cache: "no-store" });
    if (!r.ok) throw new Error("HTTP " + r.status);
    return await r.json();
  } finally { clearTimeout(t); }
}

/* ---------- phone: the built-in agent ---------- */
const HOST_CB = {};
window.__hostCb = (id, ok, msg) => { const p = HOST_CB[id]; if (!p) return; delete HOST_CB[id]; if (ok) p.res(msg); else p.rej(new Error(msg || "Something went wrong.")); };
/* Calls that reach the network answer later (HostBridge.kt replies through window.__hostCb). */
function nativeCall(fn, ...args) {
  return new Promise((res, rej) => {
    const id = "h" + Date.now().toString(36) + Math.random().toString(36).slice(2, 7);
    HOST_CB[id] = { res, rej };
    try { EchidnaHost[fn](id, ...args); } catch (e) { delete HOST_CB[id]; rej(e); }
  });
}
const nativeJson = (s) => { try { return s ? JSON.parse(s) : null; } catch { return null; } };
const phoneIdentity = () => (PHONE ? nativeJson(EchidnaHost.identity()) : null);

/* The agent's /health. Desktop: through Rust (backend.rs agent_health), so no CORS is involved. Phone: the
   built-in agent, which answers only while hosting is started. */
async function agentHealth(agent) {
  if (PHONE) {
    const hl = nativeJson(EchidnaHost.health());
    if (!hl || !hl.provider_id) throw new Error("hosting is stopped");
    return hl;
  }
  agent = linkClean(agent);
  const hl = tauri && isLoopback(agent) ? await tauri.invoke("agent_health", { agent }) : await linkGet(agent + "/health");
  if (!hl || !hl.provider_id) throw new Error("not a registered host agent");
  return hl;
}

/* Which agent this app watches: the linked one first, then the last one used, then the one the storage folder names. */
function agentCandidates() {
  if (PHONE) return [PHONE_AGENT];
  if (S.link) return [linkClean(S.link.agent)]; // linked: poll exactly the configured agent
  const c = [localStorageGet("bz-agent", ""), LV.identAgent, LINK_DEFAULT_AGENT].map(linkClean).filter(linkUrlOk);
  return [...new Set(c)];
}
const agentUrlNow = () => (PHONE ? PHONE_AGENT : LV.agentAt || agentCandidates()[0] || LINK_DEFAULT_AGENT);
function serverNow() {
  if (S.link) return linkClean(S.link.server);
  const id = phoneIdentity();
  return linkClean((id && id.coordinator) || LV.identServer || localStorageGet("bz-server", LINK_DEFAULT_SERVER));
}

/* Link to an agent that is already running. No network check and no folder check: a healthy agent is the truth. */
function linkAdopt(agent, server, hl) {
  const same = S.link && S.link.pid === hl.provider_id;
  S.link = { agent, server, pid: hl.provider_id };
  try { if (!PHONE) localStorage.setItem("bz-agent", agent); localStorage.setItem("bz-server", server); localStorage.removeItem("bz-unlinked"); } catch { /* fine */ }
  if (!same) {
    // a different (or first) host: start the live view from zero; only the agent's and network's numbers count
    Object.assign(H(), { id: hl.provider_id, state: "vetting", pieces: [], ok: 0, fail: 0, paused: !!hl.forced && !hl.on, offSince: 0, liveReplicas: hl.replicas, liveUsed: hl.used_bytes, liveCap: hl.capacity_bytes });
    H().activity = [];
    LV.firstHl = LV.firstP = true; // the first numbers after linking are a starting point, not news
    log(PHONE ? "Hosting on this phone" : "Linked to the host agent on this device", "ok");
  }
  save();
  syncAutostart(); // laptop: keep the Windows start-up script in step with this host
}
/* Laptop: hosting starts again by itself when Windows starts (a hidden script in the Startup folder runs the agent
   from its storage folder), unless switched off in Account. The phone does the same with its BootReceiver. */
function syncAutostart() {
  if (PHONE || !tauri || !S.dev || !S.dev.folder) return Promise.resolve(false);
  const on = !!S.link && S.cfg.autoStart !== false;
  return tauri.invoke("set_autostart", { enable: on, project: projectDir(), dataDir: S.dev.folder })
    .then((x) => { LV.autoStart = x; return x; }, (e) => { LV.autoStart = false; if (on) log("Couldn't set hosting to start with Windows: " + e, ""); return false; });
}

/* Connect (desktop): the agent must answer, and the network must know it. */
async function linkConnect(agent, server) {
  agent = linkClean(agent); server = linkClean(server);
  if (!linkUrlOk(agent)) throw new Error("Use an agent address like http://127.0.0.1:9001");
  if (!linkUrlOk(server)) throw new Error("Use a network address like " + LINK_DEFAULT_SERVER);
  let health;
  try { health = await agentHealth(agent); }
  catch { throw new Error("No registered host agent answered at " + agent + ". Start it first (the command is below)."); }
  let list;
  try { list = (await linkGet(server + "/api/providers")).providers || []; }
  catch { throw new Error("Can't reach the network at " + server + "."); }
  if (!list.some((p) => p.provider_id === health.provider_id)) throw new Error("This agent is registered with a different network. Check the network address.");
  linkAdopt(agent, server, health);
  await linkPoll();
  linkStart();
}

function linkDisconnect() {
  delete S.link; LV.health = LV.prov = null; LV.err = ""; LV.agentAt = "";
  try { localStorage.setItem("bz-unlinked", "1"); } catch { /* fine */ } // don't re-adopt until the user links or starts again
  save();
}

/* Poll every few seconds. In the apps this always runs, linked or not, so the status follows the agent. */
function linkStart() { if (!LV.timer && (S.link || tauri)) LV.timer = setInterval(() => { if (!LV.pollP) linkPoll(); }, POLL_MS); }

const STATE_MAP = { vetting: "vetting", active: "trusted", exited: "left", exiting: "trusted", suspended: "suspended" };

/* One fresh read of the agent and the network. A call made while one is in flight waits for it and then reads again,
   so `await linkPoll()` always ends with numbers taken after the call. */
async function linkPoll() {
  if (S.stage !== "done") return;
  while (LV.pollP) await LV.pollP.catch(() => {});
  LV.pollP = pollOnce();
  try { await LV.pollP; } finally { LV.pollP = null; }
  if (typeof softRefresh === "function") softRefresh();
}
async function pollOnce() {
  {
    let hl = null, at = "";
    for (const a of agentCandidates()) {
      try { hl = await agentHealth(a); at = a; break; } catch { /* try the next */ }
    }
    LV.health = hl; LV.agentAt = at; LV.at = Date.now();
    if (hl) {
      LV.auto = ""; LV.autoErr = ""; LV.err = ""; // healthy agent: no stale "couldn't start" left on screen
      const unlinked = localStorageGet("bz-unlinked", "") === "1";
      if (tauri && (!S.link ? !unlinked : (S.link.pid !== hl.provider_id || S.link.agent !== at))) linkAdopt(at, serverNow(), hl);
    } else LV.err = "agent";
    if (S.link) {
      try {
        const list = (await linkGet(S.link.server + "/api/providers")).providers || [];
        LV.prov = list.find((p) => p.provider_id === S.link.pid) || null; LV.netErr = false;
      } catch { LV.netErr = true; }
    }
    linkApply();
  }
}

/* Pieces and GB come from the agent's /health only; spot-checks and trust state from the network. */
function linkApply() {
  const h = H(), p = LV.prov, hl = LV.health;
  if (!hl && !p) return;
  const quietHl = LV.firstHl || !hl, quietP = LV.firstP || !p;
  if (hl) LV.firstHl = false;
  if (p) LV.firstP = false;
  const was = { ok: h.ok, fail: h.fail, n: h.liveReplicas || 0, state: h.state };
  if (hl) {
    h.liveReplicas = hl.replicas; h.liveUsed = hl.used_bytes; h.liveCap = hl.capacity_bytes;
    h.paused = !!hl.forced && !hl.on; h.lastBeat = hl.on ? Date.now() : h.lastBeat;
  }
  const n = h.liveReplicas || 0;
  if (p && S.link && p.provider_id === S.link.pid) {
    h.ok = p.audits_ok || 0; h.fail = p.audits_fail || 0; h.rep = p.reputation ?? h.rep;
    h.state = STATE_MAP[p.state] || h.state;
  }
  if (!quietHl && n > was.n) { log(`Received ${n - was.n} locked piece${n - was.n > 1 ? "s" : ""}`, "acc"); if (S.cfg.nPiece) notify("New piece", `${n - was.n} locked piece${n - was.n > 1 ? "s" : ""} stored on this device.`, "acc", { os: false }); }
  if (!quietHl && n < was.n) log(`${was.n - n} piece${was.n - n > 1 ? "s" : ""} removed (deleted by the owner or moved)`, "");
  if (quietP) { save(); return; }
  if (h.ok > was.ok && Date.now() - LV.okLogAt > 60000) { LV.okLogAt = Date.now(); log(`Spot-checks passing (${h.ok} in total)`, "ok"); } // at most one line a minute
  if (h.fail > was.fail) { log(`Spot-check FAILED (${h.fail} total)`, "warn"); if (S.cfg.nFail) notify("Spot-check failed", PHONE ? "A piece didn't answer in time or didn't match." : "A piece didn't match. Don't edit or delete files in the agent's folder.", "warn"); }
  if (h.state !== was.state) {
    if (h.state === "trusted") notify("Trial passed", "You're a trusted host now.", "ok");
    if (h.state === "suspended") notify("Hosting suspended", "Spot-checks found pieces that were changed or missing.", "warn");
    log(`Network status: ${p ? p.state : h.state}`, h.state === "suspended" ? "warn" : "ok");
  }
  save();
}

/* Status shown on Home and in the sidebar while linked. */
function linkStatus() {
  const h = H(), hl = LV.health, p = LV.prov;
  if (h.state === "left") return { key: "left", title: "You've left the network", sub: "No pieces are stored here any more.", tone: "off" };
  if (h.state === "suspended") return { key: "susp", title: "Hosting is suspended", sub: "Spot-checks found pieces that were changed or missing.", tone: "bad" };
  // 1. The agent answered: its /health decides, whatever happened before.
  if (hl) {
    const time = hl.sim_now ? ` · network time ${hl.sim_now.slice(11, 16)}` : "";
    const net = S.link && LV.netErr ? " · can't reach the network right now" : S.link && LV.prov === null && LV.at && !LV.netErr ? " · the network doesn't list this host" : "";
    if (hl.on) return { key: "on", title: "Hosting", sub: `${hl.replicas} locked piece${hl.replicas === 1 ? "" : "s"} · ${fmt(hl.used_bytes || 0)} · checked ${Math.max(0, Math.round((Date.now() - LV.at) / 1000))} s ago${time}${net}`, tone: "on" };
    if (hl.waiting && !hl.forced && hl.scheduled_online) return { key: "paused", title: hl.waiting, sub: "Hosting starts again by itself. Inside your hours, so this counts as off." + time + net, tone: "bad" };
    if (hl.forced || hl.scheduled_online) return { key: "paused", title: "Paused", sub: (hl.scheduled_online ? "Inside your hours, so this counts as off." : "Outside your hours anyway.") + time + net, tone: hl.scheduled_online ? "bad" : "off" };
    return { key: "offhours", title: "Off hours", sub: `No penalty while off${time}${p && p.schedule_label ? " · " + p.schedule_label : ""}${net}`, tone: "off" };
  }
  // 2. No answer: starting, not checked yet, or stopped (with the reason the start failed, if it did).
  if (LV.auto) return { key: "starting", title: "Starting hosting…", sub: LV.auto, tone: "off" };
  if (!LV.at) return { key: "connecting", title: PHONE ? "Checking hosting…" : "Connecting to the host agent…", sub: PHONE ? "" : agentUrlNow(), tone: "off" };
  if (PHONE) return { key: "offline", title: "Hosting is stopped", sub: LV.autoErr ? "Couldn't start: " + LV.autoErr : "Nothing is kept or checked on this phone until you start it.", tone: "bad" };
  return { key: "offline", title: "Agent offline", sub: LV.autoErr ? "Couldn't start it: " + LV.autoErr : `Nothing answered at ${agentUrlNow()}.`, tone: "bad" };
}

/* ON/OFF. Phone: the built-in agent's switch. Desktop: the agent's own switch (POST /demo/offline | /demo/online
   with the token from provider.json, done in Rust so the token never reaches this page). Then re-read /health. */
async function linkSetPaused(off) {
  if (LV.busy) return;
  LV.busy = true;
  try {
    if (PHONE) EchidnaHost.setOn(!off);
    else if (tauri) await tauri.invoke("agent_switch", { agent: agentUrlNow(), dataDir: S.dev.folder || "", on: !off });
    else {
      const L = S.link;
      const r = await fetch(`${L.server}/api/demo/providers/${L.pid}/${off ? "offline" : "online"}`, { method: "POST" }).catch(() => null);
      if (!r || !r.ok) throw new Error(r && r.status === 409 ? "Pausing from the browser only works on a demo network. Stop the agent to pause." : "Couldn't reach the network to pause.");
    }
    log(off ? "Turned hosting off" : "Turned hosting on", off ? "" : "ok");
    toast(off ? "Hosting off" : "Hosting on");
  } catch (e) { toast(String((e && e.message) || e)); }
  finally { LV.busy = false; }
  await linkPoll();
}
/* Is the agent switched off by hand right now? (decides what ON/OFF does) */
const agentForcedOff = () => !!(LV.health && LV.health.forced === "offline");

/* ---------- hours as the network wants them ---------- */
const WEEK = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"];
/* The 7×24 grid as windows. Days with the same hours share one window, so a daily shift is a single line. */
function gridWindows(g) {
  const perDay = WEEK.map((_, d) => {
    const out = []; let s = -1;
    for (let hr = 0; hr <= 24; hr++) {
      const on = hr < 24 && g[d * 24 + hr];
      if (on && s < 0) s = hr;
      if (!on && s >= 0) { out.push([hhmm(s), hr === 24 ? "24:00" : hhmm(hr)]); s = -1; }
    }
    return out;
  });
  const groups = new Map();
  perDay.forEach((r, d) => { if (!r.length) return; const k = JSON.stringify(r); if (!groups.has(k)) groups.set(k, { r, days: [] }); groups.get(k).days.push(WEEK[d]); });
  const windows = [];
  for (const { r, days } of groups.values()) for (const [start, end] of r) windows.push({ days, start, end });
  return windows;
}
/* A preset's name, or the hours as JSON (what `python -m provider --schedule` takes). */
function agentSchedule() {
  const g = S.sched.grid;
  const pre = Object.entries(PRESETS).find(([id]) => JSON.stringify(presetGrid(id)) === JSON.stringify(g));
  return pre ? pre[0] : JSON.stringify({ label: describeGrid(g).slice(0, 60), windows: gridWindows(g) });
}
/* The hours as an object (the phone's agent sends it to the network as is). */
function scheduleObject() {
  const g = S.sched.grid, pre = Object.entries(PRESETS).find(([id]) => JSON.stringify(presetGrid(id)) === JSON.stringify(g));
  return { label: pre ? `${pre[1].label} (${pre[1].sub})` : describeGrid(g).slice(0, 60), windows: gridWindows(g) };
}
/* The network's schedule for this host as the app's 7×24 grid (Monday 00:00 first), to check a change landed. */
function gridOfSchedule(s) {
  const g = Array(168).fill(false);
  for (const w of (s && s.windows) || []) {
    const a = parseInt(w.start, 10), e = w.end === "24:00" ? 24 : parseInt(w.end, 10), len = e > a ? e - a : 24 - a + e;
    for (const d of (w.days || [])[0] === "*" ? WEEK : w.days || []) {
      const di = WEEK.indexOf(d);
      if (di >= 0) for (let i = 0; i < len; i++) g[(di * 24 + a + i) % 168] = true;
    }
  }
  return g;
}
const offerGb = () => Math.max(1, Math.round(S.dev.offer / 1e9));

/* Hours or space changed while linked.
   Phone: the built-in agent sends new hours to the network (kept only if it accepts them) and keeps the space.
   Desktop: the agent reads them when it starts (it sends new hours to the network first and keeps the old ones if
   the network refuses), so restart it when this app started it. */
async function agentApplySettings(what) {
  const L = S.link, pid = S.agentPid;
  if (!L) return;
  if (PHONE) {
    try {
      await nativeCall("update", JSON.stringify(what === "Hours" ? { schedule: scheduleObject() } : { capacity_bytes: offerGb() * 1e9 }));
      notify(`${what} updated`, "The network now uses the change.", "ok", { os: false });
    } catch (e) { notify(`${what} not changed on the network`, e.message, "warn", { os: false }); }
    await linkPoll();
    return;
  }
  const mine = !!(tauri && pid && await tauri.invoke("backend_alive", { pid }).catch(() => false));
  if (!mine) {
    notify(`${what} saved in this app only`, "The host agent reads them when it starts. Turn hosting off and on again from Account → Host agent.", "info", { os: false });
    return;
  }
  confirmBox(`Apply the new ${what.toLowerCase()} now?`, "The host agent restarts, so hosting stops for a few seconds. Your pieces stay in the folder.", "Restart agent", async () => {
    LV.busy = true; refresh();
    try {
      await tauri.invoke("backend_stop", { pid });
      for (let i = 0; i < 20 && await agentHealth(L.agent).catch(() => null); i++) await pause(250);
      await agentStart(L.agent, L.server, () => {}, L.pid);
      const capOk = !!LV.health && LV.health.capacity_bytes === offerGb() * 1e9;
      const hoursOk = !!LV.prov && JSON.stringify(gridOfSchedule(LV.prov.schedule)) === JSON.stringify(S.sched.grid.map(Boolean));
      if (hoursOk && capOk) notify(`${what} updated`, "The host agent restarted and the network now uses the change.", "ok", { os: false });
      else notify(`${what} not changed on the network`, `The agent restarted, but ${!hoursOk ? "the network kept your old hours" : "the agent kept the old space (it can't go below what's already stored)"}. Check the network is reachable, then save again.`, "warn", { os: false });
    } catch (e) { notify("Couldn't restart the host agent", String((e && e.message) || e), "warn", { os: false }); }
    finally { LV.busy = false; refresh(); }
  });
}
function agentCommand(server) {
  const port = (linkClean(S.link ? S.link.agent : localStorageGet("bz-agent", LINK_DEFAULT_AGENT)).match(/:(\d+)$/) || [, "9001"])[1];
  const q = (s) => '"' + String(s).replace(/"/g, '\\"') + '"';
  const sched = agentSchedule();
  const schedArg = sched.startsWith("{") ? "'" + sched.replace(/"/g, '\\"') + "'" : sched; // Windows PowerShell 5.1 needs \" inside
  return `python -m provider --coordinator ${server} --port ${port} --data-dir ${q(S.dev.folder || "data/host")} --name ${q(S.dev.name)} --owner ${q(S.data.name || "")} --device ${S.dev.type === "phone" ? "phone" : S.dev.type === "desktop" ? "desktop" : "laptop"} --capacity-gb ${offerGb()} --schedule ${schedArg} --advertise-host relay --yes`;
}
function localStorageGet(k, d) { try { return localStorage.getItem(k) || d; } catch { return d; } }

/* Account → Host agent / Hosting on this phone. */
function openLink() {
  if (PHONE) return openPhoneHosting();
  const L = S.link, agent = L ? L.agent : localStorageGet("bz-agent", LINK_DEFAULT_AGENT), server = L ? L.server : localStorageGet("bz-server", LINK_DEFAULT_SERVER);
  sheet("Host agent", `
    <p class="muted" style="margin:0 0 12px;font-size:14px">The host agent is the small program that actually keeps the locked pieces on this device. It never opens or runs them: it only stores them and proves it still has them. It reaches the network over the internet through the network's relay, so this device can be on any Wi-Fi.</p>
    ${L ? `<div class="list" style="margin-bottom:12px">
      <div class="li"><span class="k">Status</span><span class="v">${esc(linkStatus().title)}</span></div>
      <div class="li"><span class="k">Host ID</span><span class="v mono">${esc(L.pid)}</span></div>
      <div class="li"><span class="k">Agent</span><span class="v">${esc(L.agent)}</span></div>
      <div class="li"><span class="k">Network</span><span class="v">${esc(L.server)}</span></div></div>
      <button class="btn ghost sm" id="unlink">Unlink this app</button>` : `
    <form id="lf" novalidate style="display:grid;gap:12px">
      <div class="field"><label for="lsrv">Network address</label><input id="lsrv" value="${esc(server)}" autocapitalize="off" spellcheck="false"></div>
      <div class="field"><label for="lkey">Network key</label><input id="lkey" type="password" autocomplete="off" spellcheck="false"><span class="hint">Only needed the first time this device joins. It's handed to the agent and never saved.</span></div>
      <div class="field"><label for="lag">Agent on this device</label><input id="lag" value="${esc(agent)}" autocapitalize="off" spellcheck="false"><span class="hint">The agent listens on this device only, for this app.</span></div>
      <div class="field err" id="lerr" hidden></div>
      <button class="btn" type="submit" id="lgo">Link to a running agent</button>
    </form>`}
    ${tauri ? `<div class="list-h">Run it from this app</div>
    <div class="list">
      <div class="li"><span class="k">Network folder</span><input id="lproj" value="${esc(projectDir())}" aria-label="Network folder (arom-network)" placeholder="Found automatically" spellcheck="false"></div>
    </div>
    <div style="display:flex;gap:10px;flex-wrap:wrap;margin-top:10px">
      <button class="btn sm" id="astart">${L ? "Start the agent again" : "Start hosting on this device"}</button>
      ${S.agentPid ? `<button class="btn ghost sm" id="astop">Stop the agent</button>` : ""}
    </div>
    <p class="muted" id="amsg" style="font-size:12.5px;margin:6px 0 0">Runs the command below with no console window. It keeps hosting when you close the app.</p>` : ""}
    <div class="list-h">Start the agent by hand (PowerShell, in the network folder: arom-network)</div>
    <div class="code" id="lcmd" style="white-space:pre-wrap;word-break:break-all">${esc(agentCommand(server))}</div>
    <button class="btn ghost sm" id="lcopy" style="margin-top:8px">Copy command</button>
    <p class="muted" style="font-size:12.5px">It uses the name, folder, space and hours you chose in this app. The first time, set <span class="mono">$env:BZ_NETWORK_KEY</span> to the network key in the same window.</p>`, (b, close) => {
    b.querySelector("#lcopy").onclick = () => copy(b.querySelector("#lcmd").textContent, "Command copied");
    const as = b.querySelector("#astart");
    if (as) as.onclick = async () => {
      const msg = b.querySelector("#amsg"), srv = b.querySelector("#lsrv"), ag = b.querySelector("#lag"), key = b.querySelector("#lkey");
      const server = linkClean(srv ? srv.value : L.server), agentUrl = linkClean(ag ? ag.value : L.agent);
      setProjectDir(b.querySelector("#lproj").value); save();
      as.disabled = true;
      try { await agentStart(agentUrl, server, (s) => { msg.textContent = s; }, null, key ? key.value : ""); close(); refresh(); notify("Hosting started", "The host agent is running on this device.", "ok", { os: false }); }
      catch (x) { as.disabled = false; msg.textContent = x.message; }
    };
    const ast = b.querySelector("#astop");
    if (ast) ast.onclick = () => confirmBox("Stop the agent?", "If it's inside your hours, this counts as being off. Your pieces stay in the folder.", "Stop", async () => {
      try { await tauri.invoke("backend_stop", { pid: S.agentPid }); delete S.agentPid; save(); toast("Agent stopped"); } catch (e) { toast(String(e)); }
      close(); linkPoll();
    });
    const un = b.querySelector("#unlink");
    if (un) un.onclick = () => { linkDisconnect(); close(); refresh(); toast("Unlinked. The agent keeps running on its own."); };
    const f = b.querySelector("#lf");
    if (f) {
      const srv = b.querySelector("#lsrv");
      srv.oninput = () => { b.querySelector("#lcmd").textContent = agentCommand(linkClean(srv.value) || LINK_DEFAULT_SERVER); };
      f.onsubmit = async (e) => {
        e.preventDefault();
        const btn = b.querySelector("#lgo"), err = b.querySelector("#lerr");
        btn.disabled = true; btn.textContent = "Linking…"; err.hidden = true;
        try { await linkConnect(b.querySelector("#lag").value, srv.value); close(); refresh(); notify("Linked", "This app now shows the real host agent on this device.", "ok", { os: false }); }
        catch (x) { btn.disabled = false; btn.textContent = "Link to a running agent"; err.textContent = x.message; err.hidden = false; }
      };
    }
  });
}

/* Phone: start/stop the built-in agent, and the two Android settings that keep it running with the screen off. */
function openPhoneHosting() {
  const id = phoneIdentity(), hl = LV.health, st = linkStatus(), free = EchidnaHost.batteryFree();
  sheet("Hosting on this phone", `
    <p class="muted" style="margin:0 0 12px;font-size:14px">This phone keeps locked pieces in the app's own storage and answers the network's spot-checks. It reaches the network over the internet through the network's relay, so it works on any Wi-Fi or mobile data. A notification shows while it's hosting, even with the app closed.</p>
    <div class="list" style="margin-bottom:12px">
      <div class="li"><span class="k">Status</span><span class="v">${esc(st.title)}</span></div>
      ${id ? `<div class="li"><span class="k">Host ID</span><span class="v mono">${esc(id.provider_id)}</span></div>
      <div class="li"><span class="k">Network</span><span class="v">${esc(id.coordinator)}</span></div>` : ""}
      ${hl ? `<div class="li"><span class="k">Since started</span><span class="v">${hl.received} received · ${hl.served} sent · ${hl.checks} checks answered</span></div>` : ""}
      ${hl && hl.last_error ? `<div class="li"><span class="k">Last problem</span><span class="v">${esc(hl.last_error)}</span></div>` : ""}
    </div>
    <div style="display:flex;gap:10px;flex-wrap:wrap">
      ${hl ? `<button class="btn ghost sm" id="pstop">Stop hosting</button>` : `<button class="btn sm" id="pstart" ${id ? "" : "disabled"}>Start hosting</button>`}
    </div>
    <div class="list-h">With the screen off</div>
    <div class="list">
      <div class="li"><span class="row-ic">${I.bolt}</span><div style="flex:1"><b style="font-weight:500">Battery saver</b><div class="muted" style="font-size:13px">${free ? "✓ Android lets Echidna’s Source run in the background." : "Android may pause hosting to save battery. Allow it to run in the background."}</div></div>${free ? "" : `<button class="btn ghost sm" id="pbat">Allow</button>`}</div>
      <div class="li"><span class="row-ic">${I.bell}</span><div style="flex:1"><b style="font-weight:500">Hosting notification</b><div class="muted" style="font-size:13px">Shows that hosting is running. Android needs it for apps that work in the background.</div></div><button class="btn ghost sm" id="pnot">Allow</button></div>
    </div>`, (b, close) => {
    const s = b.querySelector("#pstart");
    if (s) s.onclick = async () => { close(); await agentStartNow(PHONE_AGENT, serverNow(), null); };
    const x = b.querySelector("#pstop");
    if (x) x.onclick = () => confirmBox("Stop hosting?", "If it's inside your hours, this counts as being off. Your pieces stay on the phone.", "Stop", async () => {
      EchidnaHost.stop(); log("Stopped hosting", ""); close(); await linkPoll(); refresh();
    });
    const bat = b.querySelector("#pbat"); if (bat) bat.onclick = () => EchidnaHost.openBatterySettings();
    b.querySelector("#pnot").onclick = () => { EchidnaHost.askNotifications(); toast("If Android asks, allow notifications"); };
  });
}

/* Leaving for real: the network copies this host's pieces to other hosts while it still answers, then removes
   them here; only then does the agent stop. Desktop: `python -m provider --exit` (backend.rs leave_network).
   Phone: the built-in agent. */
function openLeaveLinked(thenDelete) {
  const L = S.link, n = H().liveReplicas || 0;
  sheet("Leave the network", `
    <p style="margin:0 0 12px">${n ? `Your <b>${n} locked piece${n === 1 ? "" : "s"}</b> are copied to other hosts first, so nobody's files are put at risk. Keep this device on and online until it's done.` : "You don't keep any pieces right now."}</p>
    <div class="exit-steps" id="xs">
      <div data-x="0"><i></i><span>Tell the network you're leaving</span></div>
      <div data-x="1"><i></i><span>Copy ${n} piece${n === 1 ? "" : "s"} to other hosts</span></div>
      <div data-x="2"><i></i><span>Stop hosting and clear this device</span></div>
    </div>
    <div class="prog" style="margin:14px 0"><i id="xbar" style="width:0%"></i></div>
    <div class="field err" id="xerr" hidden></div>
    <button class="btn danger-btn" id="xgo" style="width:100%">${thenDelete ? "Leave and reset this app" : "Leave the network"}</button>`, (b, close) => {
    const rows = [...b.querySelectorAll("[data-x]")], bar = b.querySelector("#xbar"), err = b.querySelector("#xerr"), btn = b.querySelector("#xgo");
    const step = (i) => { rows.forEach((r, j) => r.className = j < i ? "done" : j === i ? "run" : ""); bar.style.width = (i / rows.length * 100) + "%"; };
    btn.onclick = async () => {
      btn.disabled = true; btn.textContent = "Leaving…"; err.hidden = true;
      try {
        step(0);
        if (PHONE) await nativeCall("leave");
        else await tauri.invoke("leave_network", { project: projectDir(), dataDir: S.dev.folder || "" });
        step(1);
        let gone = false;
        for (let i = 0; i < 100 && !gone; i++) {
          const list = (await linkGet(L.server + "/api/providers").catch(() => null) || {}).providers;
          const me = list && list.find((p) => p.provider_id === L.pid);
          gone = !!list && (!me || me.state === "exited");
          if (!gone) await pause(2000);
        }
        if (!gone) throw new Error("The network hasn't finished moving the pieces yet. Keep hosting on and try again in a few minutes.");
        step(2);
        if (PHONE) EchidnaHost.forget();
        else {
          if (S.agentPid) await tauri.invoke("backend_stop", { pid: S.agentPid }).catch(() => {});
          delete S.agentPid;
          await tauri.invoke("set_autostart", { enable: false, project: projectDir(), dataDir: S.dev.folder || "" }).catch(() => {});
          await tauri.invoke("archive_identity", { dataDir: S.dev.folder || "" }).catch(() => {});
        }
        step(3);
        Object.assign(H(), { state: "left", pieces: [], paused: false, offSince: 0, liveReplicas: 0, liveUsed: 0 });
        delete S.link; LV.health = LV.prov = null;
        log("Left the network: every piece was moved to other hosts", "ok"); save();
        setTimeout(() => { close(); if (thenDelete) wipe(); else { refresh(); notify("You've left the network", `${n} piece${n === 1 ? "" : "s"} moved safely to other hosts.`, "ok"); } }, 500);
      } catch (e) {
        btn.disabled = false; btn.textContent = "Try again"; err.textContent = (e && e.message) || String(e); err.hidden = false;
      }
    };
  });
}
/* ---------- running the agent from the app (desktop: backend.rs; phone: the built-in agent) ---------- */
const DEFAULT_PROJECT = ""; // empty: the app uses the arom-network folder that came with it
function projectDir() { return localStorageGet("bz-project", DEFAULT_PROJECT); }
function setProjectDir(v) { try { v = String(v || "").trim(); if (v && v !== DEFAULT_PROJECT) localStorage.setItem("bz-project", v); else localStorage.removeItem("bz-project"); } catch { /* fine */ } }
/* Start hosting. A device that hasn't joined yet registers first; `key` is the network key (first time only). */
async function agentStart(agentUrl, server, onStep = () => {}, expectId = null, key = "") {
  try { localStorage.removeItem("bz-unlinked"); } catch { /* fine */ }
  if (PHONE) {
    if (!phoneIdentity()) {
      if (!linkUrlOk(linkClean(server))) throw new Error("Use a network address like " + LINK_DEFAULT_SERVER);
      onStep("Joining the network…");
      await nativeCall("join", JSON.stringify({ server: linkClean(server), key: key || "", name: S.dev.name, owner: S.data.name || "", capacity_bytes: offerGb() * 1e9, schedule: scheduleObject() }));
    }
    EchidnaHost.setConditions(!!S.cfg.chargerOnly, !!S.cfg.wifiOnly);
    try { EchidnaHost.askNotifications(); } catch { /* optional */ }
    onStep("Starting hosting…");
    const bad = EchidnaHost.start();
    if (bad) throw new Error(bad);
    let up = null;
    for (let i = 0; i < 40 && !up; i++) { await pause(250); up = await agentHealth(PHONE_AGENT).catch(() => null); }
    if (!up) throw new Error("Hosting didn't start.");
    const id = phoneIdentity();
    linkAdopt(PHONE_AGENT, linkClean((id && id.coordinator) || server), up); linkStart();
    await linkPoll();
    return;
  }
  if (!linkUrlOk(agentUrl) || !linkUrlOk(server)) throw new Error("Check the network and agent addresses.");
  const port = +((agentUrl.match(/:(\d+)$/) || [])[1] || 9001);
  // already running? just link to it: no second agent, and no folder check (that's only for launching)
  let up = await agentHealth(agentUrl).catch(() => null);
  if (up) { linkAdopt(agentUrl, server, up); linkStart(); await linkPoll(); return; }
  if (!S.dev.folder || !/^[a-z]:\\/i.test(S.dev.folder)) throw new Error("Pick a storage folder first (Space → Storage location).");
  onStep("Starting the agent…");
  const pid = await tauri.invoke("start_host_agent", {
    project: projectDir(), coordinator: server, port, dataDir: S.dev.folder, name: S.dev.name, owner: S.data.name || "",
    device: ["laptop", "desktop", "phone", "server"].includes(S.dev.type) ? S.dev.type : "laptop",
    capacityGb: offerGb(), schedule: agentSchedule(), advertiseHost: "relay", networkKey: key || null,
    expectId,
  });
  S.agentPid = pid; save();
  for (let i = 0; i < 60 && !up; i++) {
    await pause(500);
    onStep("Joining the network" + ".".repeat(1 + (i % 3)));
    up = await agentHealth(agentUrl).catch(() => null);
    if (!up && i > 4 && !(await tauri.invoke("backend_alive", { pid }))) break;
  }
  if (!up) {
    const out = await tauri.invoke("backend_log", { kind: "host-agent" }).catch(() => "");
    const keyMsg = /network key|BAD_NETWORK_KEY/i.test(out) ? (key ? " The network key is wrong." : " This network needs its network key.") : "";
    throw new Error("The agent didn't start." + (keyMsg || (out ? " Last output: " + out.split("\n").filter(Boolean).slice(-3).join(" · ") : "")));
  }
  linkAdopt(agentUrl, server, up); linkStart();
  await linkPoll();
}

/* When the app opens: make sure this device is hosting.
   Phone: hosting was on last time → start the built-in agent again (it may already be running).
   Desktop:
   - An agent already answers (linked one, last used one, or the one the storage folder names): link to it. Done.
   - Linked before but down: restart that same agent (the folder must hold that host, see backend.rs).
   - Not linked, but the storage folder holds a registered host: start it and link to it.
   - Otherwise (never set up): do nothing; setup or Account → Host agent starts the first one. */
async function agentAutoStart() {
  if (!tauri || S.stage !== "done" || !S.dev || (S.host && S.host.state === "left")) return;
  if (PHONE) {
    linkStart();
    await linkPoll();
    if (LV.health || !phoneIdentity() || !EchidnaHost.wantsHosting()) return;
    await agentStartNow(PHONE_AGENT, serverNow(), null);
    return;
  }
  const ident = S.dev.folder ? await tauri.invoke("agent_identity", { dataDir: S.dev.folder }).catch(() => null) : null;
  if (ident) { LV.identAgent = "http://127.0.0.1:" + ident.port; LV.identServer = ident.coordinator || ""; }
  linkStart();
  await linkPoll();
  if (LV.health) return; // already running: polling adopted it
  let agent, server, expect;
  if (S.link) { agent = S.link.agent; server = S.link.server; expect = S.link.pid; }
  else if (ident && ident.coordinator && localStorageGet("bz-unlinked", "") !== "1") { agent = LV.identAgent; server = ident.coordinator; expect = ident.provider_id; }
  else return;
  await agentStartNow(agent, server, expect);
}

/* Start the agent from the app (auto-start, or the one-click Start on "Agent offline"). */
async function agentStartNow(agent, server, expect) {
  if (LV.auto) return;
  const paint = () => { if (typeof paintLive === "function") paintLive(); };
  LV.auto = PHONE ? "Starting hosting on this phone…" : "Starting the host agent on this device…"; LV.autoErr = ""; paint();
  try {
    await agentStart(agent, server, (s) => { LV.auto = s; paint(); }, expect);
    notify("Hosting started", PHONE ? "This phone is hosting. A notification shows while it runs." : "The host agent is running on this device.", "ok", { os: false });
  } catch (e) { LV.autoErr = (e && e.message) || String(e); }
  LV.auto = "";
  await linkPoll(); // a healthy agent clears the error by itself
  if (typeof softRefresh === "function") softRefresh(); else paint();
}

/* One click on "Agent offline" / "Hosting is stopped": restart the known host; never set up yet → open the sheet. */
async function agentStartClick() {
  if (PHONE) return phoneIdentity() ? agentStartNow(PHONE_AGENT, serverNow(), null) : openLink();
  if (S.link) return agentStartNow(S.link.agent, S.link.server, S.link.pid);
  const ident = S.dev && S.dev.folder ? await tauri.invoke("agent_identity", { dataDir: S.dev.folder }).catch(() => null) : null;
  if (ident && ident.coordinator) return agentStartNow("http://127.0.0.1:" + ident.port, ident.coordinator, ident.provider_id);
  openLink();
}
