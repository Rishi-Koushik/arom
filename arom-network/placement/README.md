# Module 02: Schedule-aware placement

| | |
|---|---|
| **Model** | Sonnet 5.5 |
| **Effort** | high |
| **Priority** | Core |
| **Time budget** | 1.5–2 h |
| **Depends on** | `CONTRACT.md` only. Pure functions; no DB, no network. |

## Read first
1. `../README.md`
2. `../CONTRACT.md` §5 (clock and slots), §6 (schedules, presets, coverage), §11.2 (your exact function signatures), §16 (where you are called)

## Your job
This is the heart of the team's idea. Each host says **when its device is usually on** when its account is created. Pick the **3 devices whose hours together cover the whole day**, so every file stays reachable 24/7.

You also answer three questions for everyone else:
- Is this device supposed to be on right now?
- Are we near a schedule edge?
- When does it next come on?

## You own
- `placement/` (package; **standard library only**). It must also run on an Android phone under Termux, because the provider agent imports it.
- `shared/presets.json`: the 7 presets from CONTRACT §6, as `{"<key>": {"label", "windows"}}`.

## Functions (exact signatures in CONTRACT §11.2)

Export them all from `placement/__init__.py`.

### `validate_schedule(schedule) -> dict`
Returns a normalized **copy**:
- days lowercased and de-duplicated; `["*"]` expanded to all 7 days
- times rounded to 15 minutes (start down, end up), with `"24:00"` allowed as an end
- windows sorted
- a generated `label` if missing (e.g. `"Mon–Fri 09:00–18:00"`, `"Daily 22:00–06:00"`)

Raises `ValueError` with a clear human message when:
- there are no windows
- a day name is unknown
- `start == end`
- a time is malformed
- the total is less than 1 hour/week

### `schedule_slots(schedule) -> list[bool]`
- 672 booleans; slot 0 = Monday 00:00 IST.
- For a window on day `d` from `s` to `e`, mark `[d*96 + s//15, …)`.
- If `e <= s` (and e ≠ 24:00), the window continues into day `d+1`, **wrapping modulo 672**, so Sunday night spills into Monday.

**Tip:** build a Python **int bitmask** (bit i = slot i) as well. The search below gets much faster with `|`, `&` and `.bit_count()`.

### Time queries
- **`is_online(schedule, sim_dt)`:** convert `sim_dt` to IST, compute the slot, look it up.
- **`near_boundary(schedule, sim_dt, minutes=15)`:** True if the on/off state at `sim_dt − minutes`, `sim_dt` or `sim_dt + minutes` differs.
- **`next_change` / `next_online`:** scan forward slot by slot (at most 672). Return a tz-aware IST datetime at the slot start, or `None` if there's never a change, or never online.

### `coverage(schedules, probs=None) -> dict`
- **`c1`:** fraction of slots where ≥1 schedule is on.
- **`c2`:** fraction where ≥2 are on.
- **`expected`:** mean over slots of `1 − Π(1 − p_i)`. `p_i` comes from `probs[i][slot]` when `probs` is given; otherwise 1.0 if scheduled on, 0.0 if not.
- **`gaps`:** uncovered runs merged into `{"day":"mon","start":"02:00","end":"05:00"}`. A run that crosses midnight gets `end < start`. A run covering the whole week is `{"day":"*","start":"00:00","end":"24:00"}`.
- **`per_hour`:** 168 ints. Each is the **minimum** number of on-holders across that hour's 4 slots.

### `choose_holders(candidates, size_bytes, replicas=3, keep=None, predicted=None, max_vetting=1) -> dict`

**1. Eligible candidates:**
- `state` in `{"vetting","active"}`
- `free_bytes ≥ size_bytes`
- not already in `keep`
- the schedule validates (skip bad ones)

**2. Choose:**
- `need = replicas − len(keep)`. If there are fewer eligible than `need`, take them all and set a warning (`"Only 2 devices available; file has 2 copies"`).
- Prefilter to the best 25 candidates when there are more than 25. Rank by how many *new* slots each adds to `keep`'s union, then by reputation.
- Try **every combination** of `need` candidates.

**3. Score** each full set (keep + combination), lexicographically, higher is better:
1. `expected` (round to 3 decimals). It equals `c1` without predictions.
2. `c1`
3. `c2`
4. number of distinct `owner_name`s
5. mean reputation
6. mean free bytes

**Constraints:**
- At most `max_vetting` vetting providers in the final set.
- **Bootstrap case:** if there aren't enough `active` candidates to obey that, relax the limit **silently**, with no warning. When the network starts, *every* host is still vetting.
- Ties break deterministically by sorted ids.

**4. Return** `{"holders": keep + chosen, "c1", "c2", "expected", "gaps", "warning"}`:
- `warning` is `None` when `c1 == 1.0` and there are enough holders.
- Otherwise it's a short sentence naming the gap(s), e.g. `"No device is on Mon–Sun 02:00–05:00"`.

**Used for repair too:** 03 calls it with `keep = the healthy holders`.

## Tests (`placement/test_placement.py`, unittest)
- **Presets:** morning + evening + night → `c1 == 1.0`, `c2 == 0.0`, no gaps. `always` alone → `c1 == 1.0`.
- **Office hours alone:** mon–fri 09–18 → `c1 ≈ 45/168` (0.268) and gaps include the weekend.
- **Overnight wrap:** `{"days":["sun"],"start":"22:00","end":"06:00"}` covers Sun 22:00–24:00 and Mon 00:00–06:00 (slot 0–23).
- **Validation:** `"24:00"` end works. Rounding: `09:07 → 09:00` start, `17:52 → 18:00` end. `start==end` raises. Unknown day raises. `["*"]` expands.
- **`is_online` / `near_boundary` / `next_online`** around 13:50, 14:00 and 14:10 for the morning preset.
- **`choose_holders`:**
  - With the 6 launcher hosts (morning, evening, night, office, student, and a second night host): the result is morning + evening + one night host, with `c1 == 1.0`.
  - Repair with `keep = [morning, evening]` and the first night host excluded → picks the second night host (`c1 == 1.0`).
  - Repair with `keep = [evening, night]` and no morning host left → `c1 < 1.0` and the warning names the 06:00–09:00 gap.
  - All 6 hosts in `vetting` state → still returns 3 holders, with no warning (bootstrap).
  - With 2 candidates → 2 holders + a warning.
  - `keep` is honoured.
  - The vetting limit is honoured.
  - Predictions change the choice (a "night" host that is predicted 0.1 at night loses to a reliable one).
- **Performance:** 25 candidates → under 1 s.

## Definition of done
CONTRACT §17, and the functions match CONTRACT §11.2 exactly.

## Status (built 3 Dec 2026)
- **Works:** every function in CONTRACT §11.2, with schedules as int bitmasks of the 672 week slots and a cache by JSON.
  - `validate_schedule`: rounding, `24:00`, overnight wrap, generated labels, clear errors.
  - Time queries: `is_online`, `near_boundary`, `next_change`, `next_online`.
  - `coverage`: `c1`/`c2`/`expected`/`gaps`/`per_hour`.
  - `choose_holders`: all combinations of the best 25 candidates, the lexicographic score from this README, the vetting limit relaxed silently during bootstrap, `keep` for repairs, gap warnings like "No device is on Mon–Fri 06:00–09:00".
  - `shared/presets.json` holds the 7 CONTRACT §6 presets.
- **Additions:**
  - Each gap carries an extra `hours` field, because a run that spans several days is otherwise ambiguous.
  - `gap_text(gaps)` is exported.
  - `keep` ids are looked up in `candidates` for their schedule, so 03 passes the kept holders in too.
- **Not done / known issues:** none known.
- **How to test:** `python -m unittest discover -s placement -p "test_*.py"`. 18 tests, all passing. 25 candidates choose in well under 1 s.
