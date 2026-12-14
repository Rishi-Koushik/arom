/* Clear Sky phone motion + feel (phone only). Small, no dependencies.
   - remembers what was tapped so a sheet can grow out of that exact element (shared-element expand)
   - crossfades each bar icon between its outline and filled twin, with a blur
   - rubber-band resistance past the edges of the swipeable slider
   - hold-to-confirm for destructive buttons (pause to confirm)
   - replays the mask reveal when a page opens */
(function () {
  if (!document.documentElement.classList.contains("phone")) return;
  const RM = matchMedia("(prefers-reduced-motion: reduce)");

  /* ---- is a finger on the screen? (the app never redraws under it) ---- */
  addEventListener("touchstart", () => { window.__touching = true; }, { passive: true, capture: true });
  const lift = () => setTimeout(() => { window.__touching = false; }, 350);
  addEventListener("touchend", lift, { passive: true, capture: true }); addEventListener("touchcancel", lift, { passive: true, capture: true });

  /* ---- what was tapped (for expand) ---- */
  addEventListener("pointerdown", (e) => {
    const t = e.target.closest && e.target.closest("[data-open],[data-file],.li.click,.nav,.act,.avatar-btn,.card.click");
    window.__tapRect = t ? t.getBoundingClientRect() : null; window.__tapAt = Date.now();
  }, true);
  window.expandFrom = function (sheetEl) {
    const r0 = window.__tapRect; if (!r0 || Date.now() - window.__tapAt > 900 || RM.matches || !sheetEl.animate) return;
    const r = sheetEl.getBoundingClientRect(); if (!r.width || !r.height) return;
    const sx = Math.max(0.05, r0.width / r.width), sy = Math.max(0.03, r0.height / r.height);
    sheetEl.classList.add("expanding");
    const a = sheetEl.animate([
      { transformOrigin: "0 0", transform: `translate(${r0.left - r.left}px, ${r0.top - r.top}px) scale(${sx}, ${sy})`, borderRadius: "16px", opacity: 0.4 },
      { transformOrigin: "0 0", transform: "none", borderRadius: "30px 30px 0 0", opacity: 1 }], { duration: 460, easing: "cubic-bezier(.2,.8,.2,1)" });
    const kids = sheetEl.querySelectorAll(".sheet-h,.sheet-b"); kids.forEach((k) => k.animate([{ opacity: 0, filter: "blur(6px)" }, { opacity: 0, filter: "blur(6px)", offset: .45 }, { opacity: 1, filter: "blur(0)" }], { duration: 460, easing: "ease-out" }));
    a.onfinish = () => sheetEl.classList.remove("expanding");
  };

  /* ---- crossfade bar icons (outline <-> filled twin, with blur) ---- */
  function twinIcons() {
    document.querySelectorAll(".pill-tab").forEach((b) => {
      if (b.querySelector(".ic-on")) return; const s = b.querySelector("svg"); if (!s) return;
      s.classList.add("ic-off"); const c = s.cloneNode(true); c.classList.remove("ic-off"); c.classList.add("ic-on"); c.setAttribute("fill", "currentColor"); c.setAttribute("aria-hidden", "true"); b.appendChild(c);
    });
  }

  /* ---- rubber band past the edges of EVERY scroller (pages, panels, sheets, the slider) ---- */
  const ALWAYS = ".main, .stack-page, .prof-panel, .sheet, .sheet-b, .sl-track";
  const canScroll = (el, ax) => { const cs = getComputedStyle(el), o = ax ? cs.overflowX : cs.overflowY; return /(auto|scroll)/.test(o) && (ax ? el.scrollWidth > el.clientWidth + 1 : el.scrollHeight > el.clientHeight + 1); };
  const findScroller = (t, ax) => { for (let e = t; e && e !== document.body; e = e.parentElement) if (canScroll(e, ax)) return e; return t.closest ? t.closest(ALWAYS) : null; };
  const kids = (sc) => [...sc.children].filter((c) => { const p = getComputedStyle(c).position; return p !== "fixed" && p !== "sticky" && p !== "absolute"; });
  let rb = null;
  const show = (off) => Math.sign(off) * Math.min(150, Math.pow(Math.abs(off), 0.78) * 0.9);
  const apply = (v) => { const ax = rb.ax ? "X" : "Y"; rb.items.forEach((c) => { c.style.transform = v ? `translate${ax}(${v}px)` : ""; }); };
  addEventListener("touchstart", (e) => { rb = { t: e.target, x: e.touches[0].clientX, y: e.touches[0].clientY, ax: null, sc: null, off: 0, items: [] }; }, { passive: true, capture: true });
  addEventListener("touchmove", (e) => {
    if (!rb || RM.matches) return; const t = e.touches[0];
    if (rb.ax === null) {
      const mx = t.clientX - rb.x, my = t.clientY - rb.y; if (Math.max(Math.abs(mx), Math.abs(my)) < 6) return;
      rb.ax = Math.abs(mx) > Math.abs(my) ? 1 : 0; if (rb.ax && window.__pgWants && window.__pgWants(mx)) { rb = null; return; } rb.sc = findScroller(rb.t, rb.ax); rb.last = rb.ax ? t.clientX : t.clientY; if (!rb.sc) { rb = null; return; }
      rb.items = kids(rb.sc); rb.items.forEach((c) => { c.style.transition = "none"; }); return;
    }
    const pos = rb.ax ? t.clientX : t.clientY, d = pos - rb.last; rb.last = pos; const sc = rb.sc;
    const p = rb.ax ? sc.scrollLeft : sc.scrollTop, max = rb.ax ? sc.scrollWidth - sc.clientWidth : sc.scrollHeight - sc.clientHeight;
    if (rb.off !== 0) { const n = rb.off + d; rb.off = Math.sign(n) === Math.sign(rb.off) ? n : 0; }
    else if ((p <= 0 && d > 0) || (p >= max - 1 && d < 0)) rb.off = d;
    apply(show(rb.off));
  }, { passive: true, capture: true });
  const endRb = () => { if (!rb) return; const items = rb.items; rb = null; items.forEach((c) => { c.style.transition = "transform .55s cubic-bezier(.2,1.4,.4,1)"; c.style.transform = ""; setTimeout(() => { c.style.transition = ""; }, 600); }); };
  addEventListener("touchend", endRb, { passive: true, capture: true }); addEventListener("touchcancel", endRb, { passive: true, capture: true });

  /* ---- hold to confirm ---- */
  window.holdToConfirm = function (btn, onOk, ms = 800) {
    if (!btn) return; btn.classList.add("hold"); const label = btn.textContent; btn.innerHTML = `<i class="hold-fill"></i><span>Hold to ${label.toLowerCase()}</span>`;
    let t = null, raf = 0, t0 = 0;
    const fill = btn.querySelector(".hold-fill"), tick = () => { const p = Math.min(1, (performance.now() - t0) / ms); fill.style.transform = `scaleX(${p})`; if (p < 1) raf = requestAnimationFrame(tick); };
    const start = (e) => { e.preventDefault(); t0 = performance.now(); btn.classList.add("holding"); raf = requestAnimationFrame(tick); t = setTimeout(() => { stop(true); navigator.vibrate && navigator.vibrate(30); onOk(); }, ms); };
    const stop = (done) => { clearTimeout(t); cancelAnimationFrame(raf); btn.classList.remove("holding"); if (!done) fill.style.transform = "scaleX(0)"; };
    btn.addEventListener("pointerdown", start); ["pointerup", "pointerleave", "pointercancel"].forEach((ev) => btn.addEventListener(ev, () => stop(false)));
    btn.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); onOk(); } }); btn.onclick = (e) => e.preventDefault();
  };

  /* ---- reveal on page open ---- */
  window.revealPage = function () { const a = document.getElementById("app"); if (!a) return; a.classList.remove("reveal-on"); void a.offsetWidth; a.classList.add("reveal-on"); clearTimeout(window.__rvT); window.__rvT = setTimeout(() => a.classList.remove("reveal-on"), 1400); };

  let pend = 0;
  const tick = () => { pend = 0; twinIcons(); };
  new MutationObserver(() => { if (!pend) pend = setTimeout(tick, 30); }).observe(document.documentElement, { childList: true, subtree: true });
  document.addEventListener("DOMContentLoaded", () => { revealPage(); tick(); });
})();
