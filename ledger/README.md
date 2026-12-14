# Module 07: Ledger (billing + host earnings)

| | |
|---|---|
| **Model** | Sonnet 5.5 |
| **Effort** | medium |
| **Priority** | Core (small) |
| **Time budget** | 1–1.5 h |
| **Depends on** | `CONTRACT.md` §3 (pricing config), §7 (tables), §11.1, §11.4, §15 |

## Read first
1. `../README.md`
2. `../CONTRACT.md` §3, §7, §11.1 (context), **§11.4 (your functions)**, **§15 (money rules)**

## Your job
The fake-money economy, in demo credits with no real payments:
- **Users** pay per GB-month, in tiers.
- **Hosts** earn per GB-hour of copies they really keep. Hours they're scheduled off still count; hours they **promised** to be on but weren't, don't.
- **New hosts** have part of their pay held back. It's released on a graceful exit and forfeited if they cheat.

You also quote our price against Google One and Backblaze B2.

## You own
`ledger/` (package, stdlib only). You may create tables prefixed `ledger_` if you need them; usually the shared `ledger` table is enough.

## Functions (exact signatures in CONTRACT §11.4)

### `tiered_monthly_paise(gb, tiers) -> (total_paise, breakdown)`
Bands are cumulative, like income tax. With the default tiers, 1200 GB costs:

| Band | Paise |
|---|---|
| 100 × 30 | 3,000 |
| 900 × 25 | 22,500 |
| 200 × 20 | 4,000 |
| **Total** | **29,500 (= ₹295)** |

### `on_sim_hour(ctx, hour_start)`
For each user with stored files:
- `stored_bytes` = Σ `size_cipher` of their non-deleted files whose derived status ≠ `lost`
- `gb = stored_bytes / 1e9 × demo_billing_scale` (scale only in demo mode)
- `charge = tiered_monthly_paise(gb) / 720`

For each provider (not exited, not suspended):
- `gb` from its replicas with status `stored`
- `earn = gb × payout_paise_per_gb_month / 720`, **only if** `ctx.provider_status(row)` is `online` or `offline_expected`
- if state is `vetting`: split into `hold` (hold_pct%) and `earn`

Then:
- Insert the rows with `sim_time = hour_start`.
- Emit **one** `ledger.entry` per party per hour. Skip zero amounts.
- Must be **idempotent per hour**: if 01 calls twice for the same `hour_start`, the second call is a no-op. Track the last processed hour in a `ledger_meta` table.

### `on_provider_event(ctx, provider_id, kind)`
- `graceful_exit` → a `release` row for the current held balance.
- `suspended`, `tamper` or `bad_proof` → a `forfeit` row for the current held balance.
- `promoted` → nothing; future pay is no longer held.

Held balance = Σ hold − Σ release − Σ forfeit.

### `summary(ctx)`
The shape in CONTRACT §11.4.
- **`monthly_estimate_paise`:** the user's current GB priced for a full month.
- **`platform`:** `billed` = Σ charge, `paid` = Σ earn + Σ release, `margin` = billed − paid.

### `quote(gb, config)`
- **ours:** `tiered_monthly_paise`.
- **Google:** the smallest plan in `compare.google_one_monthly_paise` with plan gb ≥ requested, else `None` with `google_plan: "no single plan"`.
- **B2:** `gb/1000 × b2_usd_per_tb_month × inr_per_usd × 100` paise.
- **Cost to us:** `gb × (replicas × payout + platform_overhead)`.
- **Margin:** `ours − cost`.
- **Round** to whole paise.

## Tests (`ledger/test_ledger.py`; temp SQLite with the CONTRACT §7 schema; fake ctx)
- **Tiers:** 100 GB → 3,000 paise; 1,200 GB → 29,500; 2,000 GB → 45,500; 12,000 GB → 3,000 + 22,500 + 180,000 + 36,000 = 241,500.
- **Quote(1200):** Google → 2 TB plan 65,000. B2 → 1.2 × 6.95 × 87 = 725.58 → 72,558 paise. Cost = 1,200 × (3×5 + 2) = 20,400. Margin = 29,500 − 20,400 = 9,100.
- **Earnings by status:**
  - `offline_unexpected` → no earning
  - `offline_expected` → earning
  - vetting → 50% hold
  - graceful exit → release
  - bad proof → forfeit
- **Idempotency:** calling `on_sim_hour` twice for the same hour adds nothing.
- **Demo scale:** 5 MB stored with scale 1000 → billed as 5 GB.

## Definition of done
CONTRACT §17, and all of the above.

## Status (built 3 Dec 2026)
- **Works:** `tiered_monthly_paise`, `on_sim_hour`, `on_provider_event`, `summary`, `quote`, exactly as described above.
  - **Hourly run:** idempotent per hour (a `ledger_meta` table holds the last processed hour) and done in one transaction. It emits one `ledger.entry` per party per hour.
  - **Earnings:** only for `online` or `offline_expected` hosts. Vetting hosts have 50% held; held pay is released on a graceful exit and forfeited on suspension, tamper or a bad proof.
  - **Numbers match the README:** 1,200 GB = 29,500 paise, quote 1,200 GB → Google 65,000, B2 72,558, cost 20,400, margin 9,100.
- **Not done / known issues:**
  - The user's charge uses the *current* stored bytes at each hour. There's no proration within an hour.
- **How to test:** `python -m unittest discover -s ledger -p "test_*.py"`. 6 tests, all passing.
