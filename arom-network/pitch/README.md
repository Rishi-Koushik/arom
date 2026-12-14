# Module 12: Pitch kit (no code)

| | |
|---|---|
| **Model** | Sonnet 5.5 |
| **Effort** | medium |
| **Priority** | Core |
| **Time budget** | 1 h, then update after module 10's `DEMO.md` exists |
| **Depends on** | `../comparison.html`, `../SCOPE.md`, `../README.md`, `../CONTRACT.md` §0 |

## Read first
1. `../README.md`, `../SCOPE.md`, `../CONTRACT.md` §0
2. `../comparison.html`. Open it in a browser. It has the benchmark, the **"pre-existing ideas vs ours"** table, and the Hack With Hyderabad 4.0 relevance notes.
3. `../docs/background/` (optional history)

## Event facts (from the organiser's page)
- Hack With Hyderabad 4.0, by Devnovate × Hack With India, at the Microsoft Office, Hyderabad, on 18 Dec 2026.
- 8 hours, offline, teams of 2–6, all skill levels, tagged "AI".
- Perks include internships/PPOs and credits.
- **No public judging rubric.** Assume real-world impact, a working prototype, AI use and presentation.

## You own
`pitch/`: write these files:
1. **`PITCH.md`: a 3-minute script** that follows `tests/DEMO.md` once it exists.
   - Hook in the first 15 s: the problem in one human sentence.
   - Say **"AI"** within the first 30 s, honestly: plain-language hours + learned availability.
   - The idea: 3 copies on 3 devices whose usage times together cover the day.
   - The live demo beats.
   - Close with impact + the ask (a campus pilot).
2. **`SLIDES.md`: a 7-slide outline** with speaker notes (titles, 3 bullets max per slide, what's on screen):
   1. Problem
   2. Idea (the 24-hour ring)
   3. How it works (encrypt → 3 complementary devices → proofs → self-repair)
   4. Live demo
   5. Why it's different (prior-art table)
   6. Numbers (cost vs B2/Google, honestly)
   7. Roadmap + team
3. **`QA.md`: judge questions with 2–3 sentence answers.** At least:
   - Isn't this Storj / Sia / Filecoin?
   - Why 3 full copies instead of erasure coding? (Works even when only one device is on; simpler; costs 3× space; erasure coding later when hours overlap.)
   - What if all three devices are off? (Placement guarantees coverage; otherwise it warns and asks for another host.)
   - Can hosts read my files? (No: browser-side AES-256-GCM; keys never leave the device.)
   - What if a host lies about its hours? (AI learns real hours; reputation; held-back pay.)
   - What if someone stores illegal content? (Hosts only see encrypted pieces; ToS and accountability are Phase 2.)
   - How do hosts get paid? (Credits now, UPI later.)
   - Does it work over the internet? (Not yet: LAN prototype; NAT traversal next.)
   - Single point of failure? (Yes, the coordinator, for now.)
   - Why would anyone host? Business model? Why not Google Drive?
   - What did you build in 8 hours vs before? Answer truthfully per the event rules.
4. **`SUBMISSION.md`:** a short project description for the Devnovate submission form.
   - 150 words, plus 5 bullet features, the tech stack, and the team name **Backslash Zero**.

## Rules
- **Honesty first.** Use `SCOPE.md`'s "cannot do" list; don't overclaim. Judges respect a prior-art slide.
- **Verify the external prices** (Google One India, Backblaze B2) the day before. Mark them "as of <date>".
- **Plain language.** No jargon without a one-line explanation.

## Status (fill in when done)
- Files written:
- Needs update after DEMO.md:
