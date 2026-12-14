# Demo runbook (draft, backend only)

> The web app and dashboard aren't built yet, so this draft runs the demo with `bzcli` and the hosts' status pages. Rewrite steps 2–6 around the web app and dashboard once the front end is wired up.

## Night before
- Laptops charged, phone hotspot ready, Python 3.12 on every laptop.
- Run `python run.py --reset --yes` on the coordinator laptop.
- Make 2 sample files: a PDF and a photo.
- `python tests\smoke.py` → 3× PASS.
- `python tests\chaos.py b d e` → all PASS.

## On stage (≈ 3 min, clock speed 360: 1 sim hour = 10 s)
| # | Say | Do |
|---|---|---|
| 1 | "Your files, on your friends' spare space, encrypted on your own device." | `python run.py` (6 hosts start). Show the 6 status pages side by side. |
| 2 | "Three devices whose hours together cover 24 hours." | `bzcli upload report.pdf`. It prints the 3 hosts (morning, evening, night) and coverage 100%. |
| 3 | "A copy is gibberish to the host." | Open `data\providers\p1\replicas\<id>.bz1` in Notepad: random bytes. |
| 4 | "A device goes off by schedule and nothing breaks." | Wait for 14:00: Lab-PC-A switches OFF on its page. `bzcli download` still works (served by the evening host). `bzcli hosts` shows `offline_expected`, so no penalty. |
| 5 | "Ransomware on a host: the network heals itself." | `POST /api/demo/providers/<night-host>/tamper` → `bzcli verify` shows `fail` → a minute later `bzcli where` shows the copy moved to Old-Phone-F. |
| 6 | "A device that promised to be on vanishes." | Close Hostel-Laptop-B's window during its shift. Its copy goes `suspect` in ~12 s, then `lost`, then repaired. |
| 7 | "Hosts earn, users pay less than Google." | `Invoke-RestMethod localhost:8000/api/ledger/quote?gb=1200` → ₹295 vs Google ₹650. Label it **demo scale**. |

## If something fails
| Problem | Recovery |
|---|---|
| A host doesn't start | Use the backup video for that step. Hosts are independent, so the rest keeps running. |
| Upload says `NO_PROVIDERS` | The hosts aren't registered yet: wait 5 s, or check `data\logs`. |
| Clock in the wrong place | `Invoke-RestMethod -Method Post localhost:8000/api/clock -Body '{"sim_now":"2026-12-18T13:50:00+05:30"}' -ContentType application/json` |

## Go / no-go
- [ ] smoke PASS on the demo laptop
- [ ] chaos b, d, e PASS on the demo laptop
- [ ] two-laptop test (`LAN-TEST.md`) done on the hotspot
- [ ] backup video recorded
