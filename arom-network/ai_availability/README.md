# Module 11: AI availability (plain-language hours + learned availability)

| | |
|---|---|
| **Model** | Sonnet 5.5 |
| **Effort** | high |
| **Priority** | Stretch, but **recommended**: Hack With Hyderabad 4.0 is tagged "AI", and this is what makes the project's relevance score 7.3 instead of 6.0 (see `comparison.html`) |
| **Time budget** | 2 h |
| **Depends on** | `CONTRACT.md` §6, §7, §10, §11.1, §11.5; uses `placement` (02) functions |

## Read first
1. `../README.md`
2. `../CONTRACT.md` §5, §6 (schedules + `expected` coverage), §10 (`ai.insight`), §11.1 (`ctx.predicted()`), **§11.5 (your functions)**

## Your job
Two small, honest uses of AI that make the team's core idea, **"3 copies on devices with different usage times"**, work better:

1. **Understand hosts' hours in plain words** at sign-up. For example "weekdays 9 to 6, weekends only evenings", or Hinglish like "raat ko 10 baje se subah 7 tak". These become a valid schedule.
2. **Learn when each device is really on** from heartbeats.
   - Hosts' promises aren't perfect. The learner starts from what the host *said* and adjusts to what it *does*.
   - Placement then uses the learned probabilities: `placement.coverage(..., probs)` and the `expected` score.
   - When a promise is broken, it raises an **AI insight**: "Faculty-PC-D says 09–18 but is usually off after 16:00".

## You own
`ai_availability/` (package). Stdlib + `httpx`, which is in `requirements.txt`. You may create tables prefixed `ai_`.

## Part A: `parse_schedule_text(text, config) -> dict`

### 1. Rules-based parser (always available; works offline)
Handles at least these forms:

| Kind | Examples |
|---|---|
| Ranges | "9 to 6", "9am-6pm", "09:00–18:00", "10 pm to 7 am" (overnight) |
| Day words | "weekdays", "weekends", "mon wed fri", "every day", "daily", "except sunday" |
| Parts of day | "mornings" 06–12, "afternoons" 12–17, "evenings" 17–22, "nights" 22–06, "always on" / "24x7", "after 7 pm" (19–24), "till 1 am" |
| Hindi/Hinglish | "subah" (morning), "dopahar" (afternoon), "shaam" (evening), "raat" (night), "roz" (daily), "baje" (o'clock) |

- **"6" after "9" with no am/pm** means 18:00 when that gives a sensible working window.
- Validate the result with `placement.validate_schedule`.
- **Return** `{"schedule", "source":"rules", "confidence", "explanation"}`:
  - `confidence` is lower when the parser had to guess
  - `explanation` is short, e.g. "Mon–Fri 09:00–18:00 (assumed 6 = 6 pm)"

### 2. LLM path (optional)
Used only if `config.ai.llm_url` is set and env `config.ai.llm_api_key_env` has a key.
- Use an **OpenAI-compatible chat-completions** endpoint, which also covers Azure OpenAI. The event is at Microsoft, so Azure credits may be available.
- **System prompt:** "Convert the user's description of when their device is ON into this JSON schema …" Include the CONTRACT §6 schema and 3 examples. Use `temperature 0`.
- Parse the JSON, then validate it with `placement.validate_schedule`.
- **On any error or invalid output, use the rules result.** Timeout 6 s.
- **Privacy:** send **only** the text the host typed. Never send file data or ids.
- Return `source: "llm"`.

## Part B: learned availability

### `run_background(ctx)`
Every **sim 15 minutes** (one slot), for each non-exited provider:
- `on = (ctx.provider_status(row) == "online")`
- update table `ai_presence(provider_id, hour_of_day, seen, total)`

Bucket by **hour of day (24 buckets)**, not by the 672 week slots. With the demo clock (1 sim day ≈ 4 min), each bucket then gets 4 observations per sim day, so learning shows up within a couple of sim days.

### `predicted_slots(ctx) -> {provider_id: [672 floats]}`
For each provider with ≥ `min_observations_per_slot` observations in most of its buckets:
- **Prior from the declared schedule** (per slot): Beta(4,1) if declared on, Beta(1,4) if declared off.
- **Posterior mean:** `p = (α + seen_h) / (α + β + total_h)`, where h is the slot's hour bucket.
- Providers without enough data are left out, so placement uses their declared schedule.

### `insights(ctx) -> {provider_id: "one line"}`
- An insight appears when declared-on hours have learned `p < 0.5` for ≥ 2 consecutive hours, or declared-off hours have `p > 0.7` (a bonus: "often on at night; good spare").
- Emit `ai.insight` once per new or changed insight.

### `GET /api/ai/predictions` support
Implemented by 01 using your functions. Make sure `predicted_slots` + `insights` give it everything it needs.

## Demo moment (agree it with module 10)
1. Each sim day, around 16:00, press "Off" for Faculty-PC-D, which promised Mon–Fri 09–18.
2. After 1–2 sim days the dashboard shows the AI insight.
3. The next uploads avoid relying on it for late-afternoon coverage: visible in `expected` coverage and holder choice.

## Tests (`ai_availability/test_ai.py`)
- **Parser:** a table of ≥ 25 phrases with expected windows, including overnight, "except", Hinglish and ambiguous cases with low confidence.
- **LLM fallback:** a fake failing endpoint still returns the rules result.
- **Learning:** synthetic observations move p in the right direction. Not enough data → provider left out. The insight text is triggered correctly.

## Definition of done
CONTRACT §17. The coordinator works the same with this module missing.

## Status (fill in when done)
- Works:
- Not done / known issues:
- How to test: `python -m unittest discover -s ai_availability -p "test_*.py"`
