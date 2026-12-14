# Laptop changes (AROM desktop)

> **Status (10 Dec 2026):** §1 themes, §2 picker and §3 textures are **done** (6 Dec). They were built differently from the steps below: the theme blocks moved into a shared `themes.css` (used by AROM and AROM Host, laptop and phone), and `texture.js` now runs everywhere. The laptop keeps amber Light, and texture stays per device. **Still open:** §4 motion and the Undo toast. See `SUPREME-README.md` §15.5.

Written 6 Dec 2026. Companion to [HANDOFF-LAPTOP.md](HANDOFF-LAPTOP.md) (what was built). This file is **what to change on the laptop**, in order. The laptop app and the phone app share `bz-app\src`, so most changes are "turn the phone-only scope off".

## 0. What is already shared (no change)
`texture.js`, `motion.js`, `app.js` (THEMES, picker), `user.js` (hooks), `index.html` (script tags). The phone-only scope is `html.phone`; the laptop never has that class.

## 1. Themes on the laptop (19 themes)
- [ ] In `styles-phone.css`, copy the 16 theme blocks (`sea rose stone basalt lilac riso clay petrol exp1…exp8`) into `styles.css` and change the selector from `:root.phone[data-theme="x"]` to `:root[data-theme="x"]`.
- [ ] Copy the shared 60/30/10 card rule: `:root.phone[data-theme^="exp"] :is(...)` → `:root[data-theme^="exp"] :is(...)`. Remove the phone-only parts of its list (`.m-top .round, .pills, .sl-pills, .pillbar .round`) and add the desktop equivalents (`.sidebar`, `.topbar`, `.nav.on`).
- [ ] Copy the 19 `.swatch.p-*` lines.
- [ ] Light theme: the phone pink-pop override (`:root.phone[data-theme="light"]`) is phone only. Decide if the laptop also gets pink. If not, leave it.
- [ ] In `app.js`, the `THEMES` extension is guarded by `classList.contains("phone")`. Remove that guard so the laptop lists them.
- [ ] `compliance.css`: each new theme already sets `--line-strong` and `--spark-line`. Re-check input borders and the focus ring on the cream/stone themes.

## 2. Picker (Hick's law)
- [ ] `app.js › themePicker()`: remove the `if (!...contains("phone")) return <flat list>` early return so the laptop gets the grouped picker (Base / Palettes / 60·30·10 / Background texture).
- [ ] `styles.css`: `.seg` is `repeat(4, 1fr)`. The phone sets 3 columns. For the wider settings pane use `repeat(4, 1fr)` and keep `.tgroup` styles (copy the "Hick" block from `styles-phone.css`).

## 3. Textures
- [ ] `texture.js`, last lines: delete the `if (…contains("phone"))` guard so `draw()` runs on the laptop too.
- [ ] Add `#texCanvas` CSS to `styles.css` (copy from the "Texture, motion and feel" block: fixed, `z-index:-1`).
- [ ] The sidebar uses a translucent `--sidebar` colour; it already lets the texture through. Check the main area: `.main` must have no solid background, or the texture is hidden.
- [ ] Redraw size: `texture.js` draws at half the window size. On a 1080p laptop that is ~1 MP. Acceptable. If RAM matters, change `S = 0.5` to `0.35`.
- [ ] Skip behind long text: `ascii`, `impress`, `thermal` (readability).

## 4. Motion
| Item | Laptop change |
|---|---|
| Expand the same element | Keep. `sheet()` already calls `expandFrom` only on phone: change `IS_PHONE &&` to nothing. Tap rect comes from `pointerdown`, works with a mouse |
| Reveal with masks | Keep. Call `revealPage()` in desktop `navTo` (the `!IS_PHONE` branch) |
| Crossfade icons | Apply to the sidebar: `twinIcons()` targets `.pill-tab`; add `.nav` icons or leave as is |
| Stage the focus | Copy `.scrim { backdrop-filter }` and the `.field:has(...)` rule unchanged |
| Rubber band | **Skip on laptop** (touch gesture; a mouse wheel has native feel). Leave in `motion.js`, it never fires without touch events |
| Pause to confirm | **Replace** hold-to-confirm with click + a 5 s **Undo** toast. In `confirmBox`, the `IS_PHONE` branch stays; add a desktop path that runs the action and shows `toast("Deleted · Undo")` that restores |
| Fitts | Keep only the larger hit areas for sidebar rows (`min-height: 40px`), not the 48 px rule |
| Doherty | Copy the `:active` press rule and `.sk` skeleton class unchanged |

## 5. Do NOT bring to the laptop
- Bottom pill bar, `+ · Home · Storage` swap, slider, profile-as-panel (phone navigation)
- Fingerprint (Android `Bio.kt`, `AROMBio`)
- `ACCESS_LOCAL_NETWORK` and cleartext manifest changes
- `glass.js` real refraction on the bar (laptop has no floating bar; keep the file only if you add a floating element)

## 6. Order and checks
1. Themes (section 1) → open the laptop app, flip through all 19. Look for unreadable text on `exp1`, `exp4`, `exp8` (light cards on dark pages) and `exp3`, `exp5` (low-contrast accent).
2. Picker (section 2).
3. Textures (section 3): pick each of the 21 once.
4. Motion (section 4): check one sheet opens from its row, one delete shows Undo.
5. Run the existing laptop tests / smoke test; nothing in the backend changed.

## 7. Open questions for you
- Does the laptop also get the pink Light theme, or keep the amber one?
- Should the texture choice be shared between phone and laptop (needs an account setting on the network) or stay per device? (Now: per device, `localStorage["bz-tex"]`.)
