# Module 08: Live network dashboard

| | |
|---|---|
| **Model** | Sonnet 5.5 |
| **Effort** | high |
| **Priority** | Core (this is what judges look at) |
| **Time budget** | 2.5 h |
| **Depends on** | `CONTRACT.md` §5, §6, §8, §10. Build with mocks first, then use the real coordinator. |

## Read first
1. `../README.md`
2. `../CONTRACT.md` §5 (clock), §6 (schedule rules), §8 (`/api/network`, `/api/clock`, demo endpoints), §10 (events)

## Your job
One projector-friendly screen (1920×1080, dark theme) served at `/dashboard/`. In 10 seconds a judge should understand: **"Devices switch on and off by their own hours, yet every file always has a device online, and when something breaks, the network heals itself."**

## You own
`dashboard/`: `index.html`, `dashboard.js`, `style.css`, `mock/*.json`.
- Plain JS + SVG.
- **No libraries, no CDN, no web fonts.** The venue may be offline.

## Layout
1. **Top bar**
   - "\0 Backslash Zero".
   - A **big sim clock**: weekday + HH:MM.
   - **Speed buttons:** pause, 1×, 60×, 360×, plus a "+2 h" jump. These call `POST /api/clock`.
   - A **demo-scale badge** when money is scaled.
2. **The 24-hour ring** (left, the hero)
   - An SVG clock face (00:00 at top, clockwise). Each host is a concentric arc track showing **today's** on-hours from its schedule. A window that started yesterday and runs overnight shows its after-midnight part.
   - A rotating **"now" hand** follows the sim clock.
   - **Track colours by status:** online = green, `offline_expected` = grey, `offline_unexpected` = red (pulsing), suspended = dark with a strike-through, exited = hidden. Add a small "vetting" badge where relevant.
   - **Under the ring, a coverage strip:** for each hour today, how many hosts are on (0 = red, 1 = amber, 2+ = green).
3. **Hosts panel**
   - One card per host: name, owner, device icon (laptop/desktop/phone/server), hours label, status, reputation bar, used/capacity, copies held, earned ₹ + held ₹.
   - **Buttons:** Off / On / Ransomware (tamper) / Bitrot / Wipe → `POST /api/demo/providers/{id}/{action}`.
4. **Files panel**
   - One row per file: owner, size, status chip.
   - **3 holder dots**, coloured by replica status, with the host name on hover.
   - "online now: 2/3", plus coverage % (`c1`).
   - Flash a row when it changes.
5. **Event feed**
   - The last ~30 events from SSE, newest on top.
   - Short human sentences with icons: "✓ Lab-PC-A proved file 3f2a… (41 ms)", "✗ Hostel-Laptop-B failed proof: copy corrupted", "↻ Repairing 3f2a… onto Library-Desktop-C", "● Faculty-PC-D went offline (scheduled)", "⚠ Faculty-PC-D is offline but promised to be on".
6. **Counters**
   - devices re-purposed, GB offered, GB stored, audits ✓/✗, repairs done, ₹ earned by hosts, ₹ saved vs Google (from `/api/network` counters).
   - Animate number changes.
7. **AI insight ticker** (only if `ai.insight` events arrive): "Says 09–18, usually off after 16:00".

## Data
- **On load:** `GET /api/network` and `GET /api/clock`. Interpolate the clock locally (`sim_now + elapsed × speed`) so the hand moves smoothly.
- **Live:** `EventSource("/api/events")`. Update incrementally from events.
- **Safety net:** re-fetch `/api/network` every 3 s.
- **Schedule arcs:** implement the CONTRACT §6 rules in JS (days, `*`, `24:00`, overnight wrap). Add a tiny self-check in the console (`dashboard.js` runs it on load with `?selftest=1`) covering the morning, evening and night presets, and an overnight window on Sunday.
- **Mock mode** (`?mock=1`): uses `mock/network.json` and simulates events every second (status flips, audits, a repair), so you can design without the backend.

## Look and feel
- Dark background, high contrast, big type (judges sit far away).
- Colour is **never** the only signal: add icons or text.
- Motion stays subtle: pulse only for problems.
- Test it at 1920×1080 and 1366×768.

## Tests
A manual checklist in Status:
- with the launcher's 6 hosts at speed 360, the ring shows the three shift hosts handing over at 06:00, 14:00 and 22:00
- the coverage strip never shows 0 while all 6 hosts are healthy
- pressing Off on a host that should be on → red pulse within ~12 s, then "suspect" dots on its files
- Ransomware → ✗ in the feed, then ↻ repair, then dots go green
- the clock buttons work
- the page survives a coordinator restart (EventSource reconnects)

## Definition of done
CONTRACT §17, and the checklist passes against the real system.

## Status (fill in when done)
- Works:
- Not done / known issues:
- Checklist results:
