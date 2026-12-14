/* Echidna’s Source background textures (desktop and phone). One static canvas behind the app, drawn once per theme/texture
   change at half resolution (no animation loop, so no battery or RAM cost). Colours come from the
   active theme's CSS variables, so every texture follows every theme.
   API: TEX.list, TEX.get(), TEX.set(id), TEX.draw()           (pure browser JS, no dependencies) */
(function () {
  const LIST = [
    ["none", "None"], ["felt", "Felt"], ["fluted", "Fluted glass"], ["thermal", "Thermal"], ["graphite", "Speckled graphite"],
    ["landscape", "Hue landscape"], ["blueprint", "Blueprint grid"], ["halftone", "Halftone"], ["grain", "Grainy gradient"],
    ["frost", "Glass texture"], ["dither", "Dithered"], ["paper", "Paper"], ["contour", "Contour lines"], ["cloud", "Cloud sky"],
    ["mosaic", "Pixel mosaic"], ["lens", "Lens"], ["stipple", "Stippled"], ["dots", "Square dot grid"], ["bokeh", "Blurred photo"],
    ["iris", "Iridescent"], ["impress", "Impressionist"], ["ascii", "ASCII"],
  ];
  const KEY = "bz-tex";
  let mem = "none", cv = null;
  const get = () => { try { return localStorage.getItem(KEY) || mem; } catch { return mem; } };
  const set = (id) => { mem = id; try { if (typeof prefsAllowed !== "function" || prefsAllowed()) localStorage.setItem(KEY, id); else localStorage.removeItem(KEY); } catch { /* memory only */ } document.documentElement.dataset.tex = id; draw(); };

  function rng(seed) { let s = seed >>> 0 || 1; return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296); }
  function hex(v) { v = (v || "").trim(); const m = /^#([0-9a-f]{3,8})$/i.exec(v); if (!m) return null; let h = m[1]; if (h.length === 3) h = [...h].map((c) => c + c).join(""); return [0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16)); }
  function colours() {
    // resolve colour-mix / var() values by painting them onto a 1px canvas
    const cs = getComputedStyle(document.documentElement), c1 = document.createElement("canvas"); c1.width = c1.height = 1;
    const x = c1.getContext("2d", { willReadFrequently: true });
    const rgb = (name, fb) => { x.clearRect(0, 0, 1, 1); x.fillStyle = "#000"; x.fillStyle = fb; x.fillStyle = cs.getPropertyValue(name).trim() || fb; x.fillRect(0, 0, 1, 1); const d = x.getImageData(0, 0, 1, 1).data; return [d[0], d[1], d[2]]; };
    return { bg: rgb("--bg", "#888"), card: rgb("--card", "#999"), ink: rgb("--ink", "#000"), acc: rgb("--accent", "#06c"), spk: rgb("--spark", "#f60"), line: rgb("--line", "#888") };
  }
  const A = (c, a) => `rgba(${c[0]},${c[1]},${c[2]},${a})`;
  const mix = (a, b, t) => [0, 1, 2].map((i) => Math.round(a[i] + (b[i] - a[i]) * t));
  const lum = (c) => (0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]) / 255;

  function noise(x, w, h, c, amt, seed) { // per-pixel grain in colour c
    const id = x.getImageData(0, 0, w, h), d = id.data, r = rng(seed);
    for (let i = 0; i < d.length; i += 4) { const n = (r() - 0.5) * amt; d[i] += c[0] > 127 ? n : -Math.abs(n) * 0.2 + n; d[i + 1] += n; d[i + 2] += n; }
    x.putImageData(id, 0, 0);
  }

  const T = {
    felt(x, w, h, C) { x.fillStyle = A(C.ink, 0.04); x.fillRect(0, 0, w, h); noise(x, w, h, C.ink, 26, 3); const r = rng(5); x.lineWidth = 1;
      for (let i = 0; i < w * h / 90; i++) { x.strokeStyle = A(r() < 0.5 ? C.ink : C.card, 0.10); const a = r() * 6.28, px = r() * w, py = r() * h; x.beginPath(); x.moveTo(px, py); x.lineTo(px + Math.cos(a) * 5, py + Math.sin(a) * 5); x.stroke(); } },
    fluted(x, w, h, C) { const f = 11; for (let i = 0; i < w; i += f) { const g = x.createLinearGradient(i, 0, i + f, 0); g.addColorStop(0, A(C.ink, 0.10)); g.addColorStop(0.45, A(C.card, 0.18)); g.addColorStop(0.55, A(C.card, 0.18)); g.addColorStop(1, A(C.ink, 0.10)); x.fillStyle = g; x.fillRect(i, 0, f, h); }
      const v = x.createLinearGradient(0, 0, 0, h); v.addColorStop(0, A(C.acc, 0.16)); v.addColorStop(1, A(C.spk, 0.10)); x.fillStyle = v; x.fillRect(0, 0, w, h); },
    thermal(x, w, h, C) { const ramp = ["#1b1b7a", "#1f6fd1", "#19c2a8", "#f2e23a", "#ff7a1a", "#e8123c", "#ffffff"]; const r = rng(11);
      for (let i = 0; i < 9; i++) { const px = r() * w, py = r() * h, rad = (0.25 + r() * 0.35) * Math.max(w, h), g = x.createRadialGradient(px, py, 0, px, py, rad);
        ramp.slice().reverse().forEach((c, k, a) => g.addColorStop(k / (a.length - 1), c + (k === 0 ? "cc" : k === a.length - 1 ? "00" : "88"))); x.fillStyle = g; x.fillRect(0, 0, w, h); }
      x.fillStyle = A(C.bg, 0.55); x.fillRect(0, 0, w, h); },
    graphite(x, w, h, C) { x.fillStyle = A(C.ink, 0.05); x.fillRect(0, 0, w, h); noise(x, w, h, C.ink, 22, 7); const r = rng(9);
      for (let i = 0; i < w * h / 55; i++) { x.fillStyle = A(r() < 0.55 ? C.ink : C.card, 0.12 + r() * 0.3); const s = r() < 0.9 ? 1 : 2; x.fillRect(r() * w, r() * h, s, s); } },
    landscape(x, w, h, C) { const n = 6; for (let k = 0; k < n; k++) { const base = h * (0.45 + k * 0.1), amp = 14 + (n - k) * 6, ph = k * 1.7; x.beginPath(); x.moveTo(0, h);
      for (let i = 0; i <= w; i += 4) x.lineTo(i, base + Math.sin(i / (60 + k * 22) + ph) * amp + Math.sin(i / (23 + k * 9) + ph * 2) * amp * 0.35); x.lineTo(w, h); x.closePath();
      x.fillStyle = A(mix(C.bg, C.acc, 0.12 + k * 0.1), 0.55); x.fill(); } },
    blueprint(x, w, h, C) { x.fillStyle = A(C.acc, 0.07); x.fillRect(0, 0, w, h); for (const [s, a] of [[8, 0.07], [40, 0.18]]) { x.strokeStyle = A(C.ink, a); x.lineWidth = 1; x.beginPath();
      for (let i = 0; i <= w; i += s) { x.moveTo(i + 0.5, 0); x.lineTo(i + 0.5, h); } for (let j = 0; j <= h; j += s) { x.moveTo(0, j + 0.5); x.lineTo(w, j + 0.5); } x.stroke(); }
      x.strokeStyle = A(C.ink, 0.35); x.strokeRect(10.5, 10.5, w - 21, h - 21); },
    halftone(x, w, h, C) { const s = 9; x.fillStyle = A(C.ink, 0.22); for (let j = 0; j < h / s + 1; j++) for (let i = 0; i < w / s + 1; i++) { const t = Math.max(0, 1 - Math.hypot(i * s - w * 0.85, j * s - h * 0.1) / (Math.max(w, h) * 0.95)); const r = t * s * 0.55; if (r < 0.4) continue; x.beginPath(); x.arc(i * s + (j % 2 ? s / 2 : 0), j * s, r, 0, 6.3); x.fill(); } },
    grain(x, w, h, C) { const g = x.createLinearGradient(0, 0, w, h); g.addColorStop(0, A(C.acc, 0.30)); g.addColorStop(0.55, A(C.spk, 0.14)); g.addColorStop(1, A(C.card, 0.2)); x.fillStyle = g; x.fillRect(0, 0, w, h); noise(x, w, h, C.ink, 46, 13); },
    frost(x, w, h, C) { for (let i = -h; i < w; i += 22) { x.fillStyle = A(C.card, 0.22); x.beginPath(); x.moveTo(i, h); x.lineTo(i + 9, h); x.lineTo(i + 9 + h, 0); x.lineTo(i + h, 0); x.fill(); } noise(x, w, h, C.card, 34, 17); },
    dither(x, w, h, C) { const B = [0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5], px = 3, cw = Math.ceil(w / px), ch = Math.ceil(h / px);
      for (let j = 0; j < ch; j++) for (let i = 0; i < cw; i++) { const d = Math.hypot(i / cw - 0.2, j / ch - 0.85) * 1.2, v = Math.max(0, 1 - d); if (v * 16 > B[(j % 4) * 4 + (i % 4)] + 0.5) { x.fillStyle = A(C.ink, 0.22); x.fillRect(i * px, j * px, px, px); } } },
    paper(x, w, h, C) { x.fillStyle = A(C.card, 0.35); x.fillRect(0, 0, w, h); noise(x, w, h, C.ink, 20, 21); const r = rng(23);
      for (let i = 0; i < w * h / 700; i++) { x.strokeStyle = A(C.ink, 0.07); const px = r() * w, py = r() * h; x.beginPath(); x.moveTo(px, py); x.quadraticCurveTo(px + r() * 14 - 7, py + r() * 14 - 7, px + r() * 22 - 11, py + r() * 22 - 11); x.stroke(); } },
    contour(x, w, h, C) { const id = x.createImageData(w, h), d = id.data, f = (u, v) => Math.sin(u * 5 + 1) * 0.5 + Math.sin(v * 6 + u * 2) * 0.4 + Math.sin((u + v) * 9) * 0.18 + Math.cos(u * 11 - v * 4) * 0.12;
      for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) { const v = f(i / w, j / h) * 7, fr = Math.abs(v - Math.round(v)); if (fr < 0.045) { const k = (j * w + i) * 4; d[k] = C.ink[0]; d[k + 1] = C.ink[1]; d[k + 2] = C.ink[2]; d[k + 3] = Math.round((0.045 - fr) / 0.045 * 120); } } x.putImageData(id, 0, 0); },
    cloud(x, w, h, C) { const g = x.createLinearGradient(0, 0, 0, h); g.addColorStop(0, A(C.acc, 0.28)); g.addColorStop(1, A(C.bg, 0)); x.fillStyle = g; x.fillRect(0, 0, w, h); const r = rng(29); const white = lum(C.bg) > 0.5 ? [255, 255, 255] : mix(C.ink, C.bg, 0.4);
      for (let i = 0; i < 16; i++) { const px = r() * w, py = r() * h * 0.8, rad = 40 + r() * 90, q = x.createRadialGradient(px, py, 0, px, py, rad); q.addColorStop(0, A(white, 0.55)); q.addColorStop(1, A(white, 0)); x.fillStyle = q; x.fillRect(px - rad, py - rad, rad * 2, rad * 2); } },
    mosaic(x, w, h, C) { const s = 12, r = rng(31), pal = [C.acc, C.spk, C.ink, C.card, C.line]; for (let j = 0; j < h; j += s) for (let i = 0; i < w; i += s) { x.fillStyle = A(pal[Math.floor(r() * pal.length)], 0.04 + r() * 0.16 * (1 - j / h * 0.6)); x.fillRect(i, j, s - 1, s - 1); } },
    lens(x, w, h, C) { const r = rng(37); for (let i = 0; i < 7; i++) { const px = r() * w, py = r() * h, rad = 30 + r() * 70, g = x.createRadialGradient(px - rad * 0.3, py - rad * 0.3, rad * 0.1, px, py, rad);
      g.addColorStop(0, A(C.card, 0.0)); g.addColorStop(0.8, A(C.acc, 0.08)); g.addColorStop(0.96, A(C.card, 0.35)); g.addColorStop(1, A(C.ink, 0.18)); x.fillStyle = g; x.beginPath(); x.arc(px, py, rad, 0, 6.3); x.fill();
      x.strokeStyle = A(C.card, 0.5); x.lineWidth = 2; x.beginPath(); x.arc(px, py, rad * 0.78, 3.6, 4.5); x.stroke(); } },
    stipple(x, w, h, C) { const r = rng(41); for (let i = 0; i < w * h / 9; i++) { const px = r() * w, py = r() * h, p = Math.pow(1 - py / h, 2.2); if (r() < p) { x.fillStyle = A(C.ink, 0.35); x.fillRect(px, py, 1.5, 1.5); } } },
    dots(x, w, h, C) { const s = 14; x.fillStyle = A(C.ink, 0.22); for (let j = s / 2; j < h; j += s) for (let i = s / 2; i < w; i += s) x.fillRect(i - 1, j - 1, 2.4, 2.4); },
    bokeh(x, w, h, C) { const r = rng(43), pal = [C.acc, C.spk, C.card, mix(C.acc, C.spk, 0.5)]; x.filter = "blur(10px)"; for (let i = 0; i < 18; i++) { x.fillStyle = A(pal[Math.floor(r() * 4)], 0.28 + r() * 0.3); x.beginPath(); x.arc(r() * w, r() * h, 14 + r() * 46, 0, 6.3); x.fill(); } x.filter = "none"; },
    iris(x, w, h, C) { const r = rng(47); x.globalCompositeOperation = lum(C.bg) > 0.5 ? "multiply" : "screen"; for (let i = 0; i < 5; i++) { const px = r() * w, py = r() * h, rad = (0.3 + r() * 0.35) * Math.max(w, h);
      const g = x.createConicGradient ? x.createConicGradient(r() * 6, px, py) : null; if (!g) break; for (let k = 0; k <= 6; k++) g.addColorStop(k / 6, `hsla(${(k * 60 + i * 47) % 360},85%,${lum(C.bg) > 0.5 ? 78 : 55}%,0.30)`);
      x.save(); x.beginPath(); x.ellipse(px, py, rad, rad * (0.4 + r() * 0.4), r() * 3, 0, 6.3); x.clip(); x.fillStyle = g; x.fillRect(0, 0, w, h); x.restore(); } x.globalCompositeOperation = "source-over"; },
    impress(x, w, h, C) { const r = rng(53), pal = [C.acc, C.spk, C.card, C.ink, mix(C.acc, C.bg, 0.5), mix(C.spk, C.bg, 0.5)]; x.lineCap = "round";
      for (let i = 0; i < 900; i++) { const px = r() * w, py = r() * h, a = -0.5 + Math.sin(py / 60) * 0.5 + r() * 0.4, l = 8 + r() * 14; x.strokeStyle = A(pal[Math.floor(r() * pal.length)], 0.10 + r() * 0.12); x.lineWidth = 3 + r() * 4; x.beginPath(); x.moveTo(px, py); x.lineTo(px + Math.cos(a) * l, py + Math.sin(a) * l); x.stroke(); } },
    ascii(x, w, h, C) { const ramp = " .:-=+*#%@", s = 11; x.font = `${s}px ui-monospace, Consolas, monospace`; x.textBaseline = "top"; x.fillStyle = A(C.ink, 0.2);
      for (let j = 0; j < h / s; j++) for (let i = 0; i < w / (s * 0.62); i++) { const u = i / (w / (s * 0.62)), v = j / (h / s), n = (Math.sin(u * 7 + v * 3) + Math.sin(v * 9 - u * 2) + 2) / 4 * Math.max(0, 1 - v * 0.7), ch = ramp[Math.min(9, Math.floor(n * 10))]; if (ch !== " ") x.fillText(ch, i * s * 0.62, j * s); } },
  };

  function draw() {
    const id = get(); document.documentElement.dataset.tex = id;
    if (id === "none" || !T[id]) { if (cv) cv.remove(), cv = null; return; }
    if (!cv) { cv = document.createElement("canvas"); cv.id = "texCanvas"; cv.setAttribute("aria-hidden", "true"); document.body.prepend(cv); }
    const S = 0.5, w = Math.ceil(innerWidth * S), h = Math.ceil(innerHeight * S); cv.width = w; cv.height = h;
    const x = cv.getContext("2d", { willReadFrequently: true }); x.clearRect(0, 0, w, h);
    try { T[id](x, w, h, colours()); } catch (e) { console.warn("texture", id, e); }
  }

  window.TEX = { list: LIST, get, set, draw };
  {
    const go = () => { draw(); new MutationObserver(draw).observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] }); let t; addEventListener("resize", () => { clearTimeout(t); t = setTimeout(draw, 250); }); };
    document.readyState === "loading" ? document.addEventListener("DOMContentLoaded", go) : go();
  }
})();
