/* Real glass for the phone bar: an SVG displacement map bends what is behind the pill (refraction at the
   rim, flat in the middle) instead of just blurring it. Chromium / Android WebView only; others keep the blur. */
(function () {
  if (!/Chrome\//.test(navigator.userAgent) || !document.documentElement.classList.contains("phone")) return;
  const NS = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(NS, "svg");
  svg.setAttribute("width", "0"); svg.setAttribute("height", "0"); svg.style.cssText = "position:absolute;pointer-events:none";
  svg.innerHTML = "<defs></defs>"; document.body.appendChild(svg);
  const defs = svg.firstChild, cache = new Map();

  // displacement map for a rounded rect: pixels near the rim push inward/outward along the edge normal
  function mapURL(w, h, r, bezel) {
    const c = document.createElement("canvas"); c.width = w; c.height = h;
    const g = c.getContext("2d"), img = g.createImageData(w, h), d = img.data, cx = w / 2, cy = h / 2;
    const sdf = (x, y) => { const qx = Math.abs(x - cx) - (cx - r), qy = Math.abs(y - cy) - (cy - r);
      return Math.hypot(Math.max(qx, 0), Math.max(qy, 0)) + Math.min(Math.max(qx, qy), 0) - r; }; // <0 inside
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
      const i = (y * w + x) * 4, s = sdf(x + .5, y + .5), depth = -s;
      let dx = 0, dy = 0;
      if (depth > 0 && depth < bezel) {
        const t = 1 - depth / bezel, mag = Math.pow(t, 1.6);          // strongest at the very rim
        const nx = sdf(x + 1.5, y + .5) - sdf(x - .5, y + .5), ny = sdf(x + .5, y + 1.5) - sdf(x + .5, y - .5);
        const n = Math.hypot(nx, ny) || 1; dx = -(nx / n) * mag; dy = -(ny / n) * mag; // sample from inside: edge shows a squeezed, flipped rim
      }
      d[i] = 128 + 127 * dx; d[i + 1] = 128 + 127 * dy; d[i + 2] = 128; d[i + 3] = 255;
    }
    g.putImageData(img, 0, 0); return c.toDataURL();
  }
  function filterFor(w, h, scale) {
    const key = w + "x" + h + "x" + scale; if (cache.has(key)) return cache.get(key);
    const id = "glass-" + cache.size, r = h / 2, bezel = Math.min(h * .32, 18);
    const f = document.createElementNS(NS, "filter");
    f.id = id; f.setAttribute("x", "0"); f.setAttribute("y", "0"); f.setAttribute("width", w); f.setAttribute("height", h);
    f.setAttribute("filterUnits", "userSpaceOnUse"); f.setAttribute("color-interpolation-filters", "sRGB");
    f.innerHTML = `<feImage href="${mapURL(w, h, r, bezel)}" x="0" y="0" width="${w}" height="${h}" result="map"/>
      <feGaussianBlur in="SourceGraphic" stdDeviation="1.2" result="soft"/>
      <feDisplacementMap in="soft" in2="map" scale="${scale}" xChannelSelector="R" yChannelSelector="G" result="bent"/>
      <feColorMatrix in="bent" type="saturate" values="1.7"/>`;
    defs.appendChild(f); cache.set(key, id); return id;
  }
  function apply() {
    document.querySelectorAll(".pills, .sl-pills, .pillbar .round.big, .pill-ind, .sl-ind").forEach((el) => {
      const w = Math.round(el.offsetWidth), h = Math.round(el.offsetHeight); if (!w || !h) return;
      const k = w + "x" + h; if (el.dataset.glass === k) return;
      const id = filterFor(w, h, /ind$|-ind/.test(el.className)  ? 16 : 24);
      el.style.backdropFilter = el.style.webkitBackdropFilter = `url(#${id}) brightness(1.06)`;
      el.dataset.glass = k; el.classList.add("glass-real");
    });
  }
  new MutationObserver(() => requestAnimationFrame(apply)).observe(document.getElementById("app"), { childList: true, subtree: true });
  window.addEventListener("resize", apply); apply();
})();
