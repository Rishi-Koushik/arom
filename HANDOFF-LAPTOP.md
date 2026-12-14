# Handoff: phone design work → laptop app (AROM desktop)

Written 6 Dec 2026. Everything below is built and running in the **phone** build of AROM (`D:\Claude\bz-app`). The laptop app shares the same `src/` folder, so most of it only needs its `.phone` scope switched off for desktop. Nothing here changes the backend.

## 1. Files, and how to bring each to the laptop
| File (in `bz-app\src`) | What it is | Laptop action |
|---|---|---|
| `styles-phone.css` | All new themes, textures CSS, motion, Fitts/Doherty/Hick rules | Copy the **theme blocks** as-is. For the rest, swap the scope `:root.phone[` → `:root[` and `html.phone` → `html` where you want it on desktop |
| `texture.js` | 21 background textures, one canvas, no dependencies | Works on desktop as is; remove the `classList.contains("phone")` check at the bottom to auto-start |
| `motion.js` | Expand-from-element, icon crossfade, rubber band, hold-to-confirm, mask reveal | Phone-only by design (touch). Keep off desktop except `expandFrom` and `revealPage` |
| `app.js` | `THEMES` list + grouped theme/texture picker | Already shared; the grouped picker only shows when `html.phone` |
| `user.js` | `sheet()` calls `expandFrom`, `confirmBox()` uses hold-to-confirm, `navTo()` calls `revealPage` | Guarded by `IS_PHONE`. Desktop keeps click-to-confirm |
| `index.html` | loads `texture.js`, `motion.js` before `legal.js` | Same file for both |

## 2. Themes (19 on phone). Same ids on both apps
**Base:** `light` (cream + senpai pink pop `#e0407f` / `#ff7eb3`), `dark` (standard), `black` (`#0c0e0c` `#d8323c` `#eaebea`).

**90 / 9 / 1** (base / pop = text, icons, buttons / spark = badges, progress, focus):
| id | 90 | 9 | 1 |
|---|---|---|---|
| `sea` | deep sea blue `#003a5c` | foam white `#f7fffc` | sunset orange `#ff6a13` |
| `rose` | rose marble `#f2d3d3` | oxblood `#4a0404` | jade `#00a86b` |
| `stone` | stone gray `#b9b9b4` | deep indigo `#2a1590` | vermilion `#e34234` |
| `basalt` | black basalt `#121416` | bone `#e3dac9` | glacier blue `#7fd3f7` |
| `lilac` | lilac `#d8c1ee` | deep plum `#4a0e5c` | velvet green `#0d5c3a` |
| `riso` | cream paper `#f4ecd6` | riso teal `#007a78` | fluorescent pink `#ff3d9a` |
| `clay` | raw clay `#d2a07a` | iron brown `#4a2410` | turquoise `#1fd1c4` |
| `petrol` | petrol blue `#0b3f4a` | ivory `#fbf6e4` | saffron gold `#f4b41a` |

**60 / 30 / 10** (`exp1`…`exp8`, same eight palettes, in the same order): 60 = page, 30 = cards/lists/bar (their own text colour `--card-ink`), 10 = accent (`--accent`, `--spark`).
| id | 60 | 30 | 10 |
|---|---|---|---|
| `exp1` | deep sea blue | foam white | sunset orange |
| `exp2` | rose marble | oxblood | jade |
| `exp3` | stone gray | deep indigo | vermilion |
| `exp4` | black basalt | bone | glacier blue |
| `exp5` | lilac | deep plum | velvet green (`#137a4b`, lifted for contrast) |
| `exp6` | cream paper | riso teal | fluorescent pink |
| `exp7` | raw clay | iron brown | turquoise |
| `exp8` | petrol blue | ivory | saffron gold |

How the 60/30/10 themes work (needed if you port them): the `exp*` blocks set `--card` to the 30% colour and `--card-ink` to its readable text colour. One shared rule then re-points `--ink`, `--ink-2`, `--ink-3`, `--line`, `--accent-soft` **inside** cards, lists, the bar and top buttons, so every existing component stays readable with no per-component edits.

Tokens every theme must define: `--bg --bg-elev --card --line --ink --ink-2 --ink-3 --accent --accent-ink --accent-soft --spark --spark-ink --spark-soft --ok --ok-soft --warn --warn-soft --err --sidebar --shadow --line-strong --spark-line` and `color-scheme`.

## 3. Your list: what was built, where, and whether it applies on the laptop
| Item | Built as | Where | Laptop |
|---|---|---|---|
| Pause to confirm | Destructive confirm button must be **held ~0.8 s** (fills, vibrates) | `holdToConfirm` in `motion.js`, used by `confirmBox` | Keep click + a 3 s undo toast instead |
| Expand the same element | Sheets grow out of the row/button you tapped (FLIP) | `expandFrom` in `motion.js`, called from `sheet()` | Yes, same code |
| Crossfade icons with blur | Bar icons swap outline ↔ filled with blur | `.ic-off/.ic-on` in CSS, twins made by `motion.js` | Yes for sidebar icons |
| Rubber band past edges | The Categories/Files/Backup slider stretches and springs back | `rubber()` in `motion.js` | Phone only (touch) |
| Reveal with masks | Content wipes in from the top (CSS mask, `@property --rv`) | `.reveal-on` + `revealPage()` | Yes |
| Stage the focus | Sheets and profile blur/dim everything behind; other fields dim while one is focused | `backdrop-filter` on `.scrim`, `.field:has()` | Yes |
| Fitts's law | Every target ≥ 48 px; bar buttons 54×48; confirm buttons full width at the thumb | `styles-phone.css` (Fitts block) | Larger hit areas only; no 48 px minimum needed |
| Hick's law | Theme picker is 3 groups + textures, one open at a time (was 19 buttons) | `themePicker()` in `app.js` | Yes, same picker |
| Doherty's law | `:active` press state in 70 ms, no tap delay, skeleton shimmer class `.sk` | CSS (Doherty block) | Yes; use `.sk` for any load > 400 ms |

### Textures (profile panel → Appearance → Background texture)
All 21 are in `texture.js`, drawn once at half resolution behind the app, coloured from the active theme (so every texture works with every theme). No animation loop. Stored in `localStorage["bz-tex"]`.

`felt` · `fluted` glass (also ribs the bottom bar) · `thermal` gradients · speckled `graphite` · single-hue `landscape` · `blueprint` grid · `halftone` · `grain` gradient · glass texture (`frost`) · `dither`ed · `paper` · `contour` lines · `cloud` sky · pixel `mosaic` · `lens` · `stipple`d gradient · square `dots` grid · blurred photo (`bokeh`, drawn, no image files) · `iris`descent shapes · `impress`ionist strokes · `ascii`/pixels.

Laptop notes: textures cover the whole window behind the content. They suit the dashboard background. Do not use `ascii`, `impress` or `thermal` behind long text. `lens` real refraction is still `glass.js` (Chromium only).

## 4. Laptop checklist
- [ ] Add `texture.js` to the laptop `index.html` (already loaded there if it shares `src/`)
- [ ] Decide the scope: replace `:root.phone[data-theme=…]` with `:root[data-theme=…]` to give the laptop all 19 themes
- [ ] Reuse `THEMES` (id, label, swatch class) for the desktop picker; swatch classes `p-*` are in `styles-phone.css`
- [ ] Desktop confirm: keep click, add undo toast
- [ ] Re-check text contrast on `exp*` themes at desktop sizes (cards are wider)
- [ ] The compliance rules in `compliance.css` (`--line-strong`, focus ring `--spark-line`) are defined per theme here; copy them with each theme

## 5. Not done / watch out
- Rubber band now covers every scroller (pages, profile panel, sheets, slider). Not tested on the real phone yet (demo browser only): rubber band and hold-to-confirm need a finger.
- Textures cost a little battery on first draw of each theme change; nothing continuous.
- `exp3` (stone + vermilion) and `exp5` accents are the lowest-contrast; check on the device.
