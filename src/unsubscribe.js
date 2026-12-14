/* One-click unsubscribe landing page: unsubscribe.html?c=<category>&t=<token>
   It unsubscribes on load (no sign-in, no confirmation step) and offers Undo.
   🧪 Prototype: with no server, it updates the email preferences saved on this device.
   At launch it POSTs { c, t } to the backend, which checks the signed token. */
(function () {
  const NAMES = { alerts: "file and hosting alerts", billing: "bills and receipts", payouts: "payout receipts", summary: "monthly summaries", news: "product news" };
  const OPTIONAL = Object.keys(NAMES);
  const q = new URLSearchParams(location.search);
  let cat = q.get("c");
  if (!OPTIONAL.includes(cat)) cat = "news";
  const msg = document.getElementById("msg");
  const keys = ["bz-req", "bz-host"];

  function setPref(categories, value) {
    let touched = false;
    for (const k of keys) {
      try {
        const s = JSON.parse(localStorage.getItem(k));
        if (!s || !s.emailPrefs) continue;
        for (const c of categories) s.emailPrefs[c] = value;
        if (categories.includes("news")) s.data.news = value;
        localStorage.setItem(k, JSON.stringify(s)); touched = true;
      } catch { /* ignore */ }
    }
    return touched;
  }
  function toast(t) { const el = document.getElementById("toast"); el.textContent = t; el.classList.add("show"); setTimeout(() => el.classList.remove("show"), 2600); }

  const done = setPref([cat], false);
  msg.innerHTML = `We won't send you <b>${NAMES[cat]}</b> any more.` + (done ? "" : " <span class='muted'>(🧪 No account on this device, so nothing was changed in the demo.)</span>");
  document.getElementById("undo").onclick = () => { setPref([cat], true); document.getElementById("main").textContent = "You're subscribed again"; msg.innerHTML = `We'll keep sending you <b>${NAMES[cat]}</b>.`; toast("Resubscribed"); };
  document.getElementById("all").onclick = () => { setPref(OPTIONAL, false); document.getElementById("main").textContent = "You're unsubscribed from all optional emails"; msg.textContent = "Only security emails, like sign-in codes, will still be sent."; toast("Unsubscribed from all optional emails"); };

  // theme follows the system (no stored preference is read or written here)
  document.documentElement.dataset.theme = matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
})();
