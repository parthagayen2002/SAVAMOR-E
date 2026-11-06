# SpendAhead — Forecasting Design (approved, D2 + D4)

Extracted from plan v1 §4. Under D1, "Spendable" now means the **spending budget** itself; savings goals are separate.

## Data-tier forecasting

### 4.1 What is forecast

- **Series:** `y_t` = daily sum of `kind = 'variable'` expenses on local date `t`. Committed and one-off expenses are excluded.
- **Range:** from the first variable expense to **yesterday**. Today is partial, so it is excluded. Missing days are zero-filled.
- **Projection:** projected cycle total = spent so far + upcoming committed (known amounts on known dates) + forecast variable spend for the remaining days.
- `history_days` = length of that series.

### 4.2 Tiers

| Tier | History | Point forecast | Uncertainty | Label shown in UI |
|---|---|---|---|---|
| 0 | < 14 days | Run-rate: mean daily variable × days left | **None**: no fan chart and no probability | "Rough estimate · based on N days" plus "Forecast unlocks in 14−N days" |
| 1 | 14–59 | Best of Tier-1 candidates (backtested) | Bootstrap Monte Carlo | "Forecast · {model display name}" |
| 2 | 60+ | Best of Tier-1 and Tier-2 candidates | Bootstrap Monte Carlo | "Forecast · best of N models" |

The **API decides the label**. Every forecast response carries `{tier, label, model, allowed_badges}`, and the frontend never builds a model name itself. That is how "never show ML labels when the tier is insufficient" is enforced.

### 4.3 Candidate models

| Model | Tier | Notes |
|---|---|---|
| `naive_mean_28` | 0, 1, 2 | Mean of the last min(28, n) days. **Always present as the baseline.** |
| `seasonal_naive_7` | 1, 2 | Repeats last week |
| `dow_mean` | 1, 2 | Mean per weekday over the last 4 weeks; captures weekend spikes |
| `ma_7`, `ma_14` | 1, 2 | Moving average over the last min(k, n) days |
| `ses` | 1, 2 | Simple exponential smoothing (statsmodels, α by MLE) |
| `croston` | 1, 2 | Built for intermittent series with many zero days, which daily student spend often is |
| `holt_winters_7` | 2 | Additive weekly seasonality; needs ≥ 28 days of training |
| `sarima` | 2 | `(p,0,q)(P,0,Q,7)`, small grid {0,1}⁴ chosen by AIC, forecasts clipped at 0 |

ARIMA will often lose on spiky, zero-inflated daily spend. The leaderboard is there to show that honestly instead of assuming it wins.

### 4.4 Backtesting: rolling-origin, chronological

- **Expanding window.** At each origin `o`, fit on `y[0:o]` and forecast `H` days.
- **Tier 1:** min train 7, `H = 7`, step 1 day.
- **Tier 2:** min train 28, `H = 14`, step 1–3 days. Use at most the last 30 origins to bound cost.
- **Fair comparison.** A model is eligible in a tier only if it can be fitted at that tier's first origin, so every model is scored on the same origins.
- **Primary metric: MAE of the H-day cumulative sum (₹).** Daily MAE is a trap here. With more than 50% zero days, the median is 0, so "always forecast ₹0" would win daily MAE and badly under-forecast the totals we actually use. Daily MAE is still reported, as information only.
- **Also reported:** bias (mean signed error) and P10–P90 interval coverage. Coverage comes from running the Monte Carlo at each origin; the target is about 80%.
- **Leakage guard (test).** Changing any data after an origin must not change that origin's forecast.

### 4.5 Model selection

- Pick the lowest cumulative MAE.
- **Parsimony tie-break:** if `naive_mean_28` is within 5% of the best, select the baseline and say so ("Simple average is as accurate as complex models for your data").
- If `n_origins < 5`, select the baseline and mark the leaderboard "not enough history to compare reliably".
- Store the result in `backtest_runs`. Recompute only when `data_fingerprint` changes, at most once per day per user.

### 4.6 Budget-overrun probability: bootstrap Monte Carlo

1. **Pool:** the last 56 days of the variable series (or all, if fewer).
2. **Stratify** so weekend effects survive. Tier 1 uses weekday vs weekend. Tier 2 uses exact day-of-week when each weekday has at least 4 observations.
3. **Simulate:** 1,000 paths × `days_left`. Each future day draws a past day from its stratum.
4. **Recentre:** scale each path multiplicatively by `model_total / bootstrap_mean_total`. The selected model sets the centre and the empirical resampling sets the spread. This avoids two contradictory "expected" numbers on screen. Skip it if the bootstrap mean is 0.
5. **Build the cumulative total** = spent so far + committed bills on their due dates + simulated path.
   - Fan chart: P10/P50/P90 per day, with the budget line.
   - Overrun probability: the share of paths ending above the budget.
   - Runway range: the distribution of the first crossing date.
6. **Seed** = hash(user_id, local_date), so numbers don't jitter on refresh. The simulator reuses the same seed (common random numbers), so before/after differences reflect the purchase, not noise.
7. **Known limitation:** iid resampling ignores autocorrelation, so intervals may come out too narrow. Backtest coverage will show this. If it is under 70%, switch to a 7-day block bootstrap.

### 4.7 Purchase simulator

Input: `price`, plus optional `category_id` and `planned_date` (default today). The purchase is treated as a one-off.

| Output | How |
|---|---|
| Safe-to-spend before/after | PLAN.md §4 formula, with `price` added to spend |
| Budget impact | `max(0, P50_total + price − budget)` = projected overspend caused by the purchase |
| Savings-goal impact | If income is set: `max(0, Σ contributions − (income − P50_total − price))` = rupees taken from savings this cycle |
| Overrun probability before/after | Rerun the Monte Carlo with the same seed |
| Cost in days of food | `price / avg daily Food spend` over the last 30 days. Hidden if there is no Food data. |
| Earliest date it fits | Day-by-day cash-flow projection over the next 90 days: income on pay days, committed bills on due days, P50 variable spend each day. Find the earliest `d` where buying at `d` keeps `income − spend ≥ Σ savings contributions` at **every** cycle end within the horizon. With no income set, the condition is `spend ≤ budget` instead. Returns `null` with "not within 3 months without cutting savings". |

Within one cycle, the purchase date doesn't change the cycle total, so the answer is usually the next pay day or a later one. The ledger handles this naturally.

### 4.8 Synthetic data generator (`domain/synthetic`)

- **Personas (seeded, reproducible):**
  - `student_hostel`: ₹12k allowance on the 1st, hostel fee, chai/UPI micro-spends, canteen
  - `young_professional_blr`: ₹55k salary on the last working day, ₹18k rent on the 5th, Swiggy/Zomato on weekend evenings, Uber, Netflix/Spotify
  - `young_professional_tight`: same, with month-end squeeze
- **Daily process:**
  - Number of transactions ~ Poisson(λ(weekday, days since payday)), with a payday boost for 3 days and tightening in the last week.
  - Category ~ multinomial.
  - Amount ~ lognormal per category.
  - Hour ~ category-specific distribution (food delivery peaks 20–23h, chai 10–12h and 16–18h).
- **Realism noise:** occasional one-offs (phone, travel), festival spikes (Diwali window), and about 5% unlogged days.
- **Labelling:** writes `source='synthetic'`, demo users get `is_demo=true`, and the UI shows a persistent "Synthetic demo data" banner.
- **Offline evaluation:** generate 50 users × 3 personas × 120 days, run the backtest, and publish aggregate MAE per model per tier in `docs/EVALUATION.md`. This is the evidence behind the forecasting claims.

---


## Implementation notes (Phase 3A, as built)

Code: `backend/app/domain/forecast/` (`series.py`, `models.py`, `backtest.py`, `engine.py`, `evaluation.py`), service `app/services/forecasting.py`, cache table `backtest_runs` (migration 0003).

| Topic | As built | Why it differs from the text above (if it does) |
|---|---|---|
| Endpoints | `GET /forecast/current` (cycle projection) and `GET /forecast/leaderboard`. | `POST /forecast/backtest` is not needed: the cache recomputes by itself whenever the history changes. |
| Tier-2 step | 2 days, the last 30 origins. | Within the planned 1–3 days; keeps a cold backtest at about 2 s. |
| SARIMA in the backtest | The (p,q,P,Q) grid search runs at the first origin and every 7th origin after it. Between searches, the last chosen order is refitted on that origin's own training window. | The full grid at all 30 origins costs about 9 s. Every fit still sees only data before its origin, and the leakage test covers SARIMA too. |
| Cache | Keyed by SHA-256 of (backtest version, tier, first date, every daily value). Only the latest run per user is kept. The demo wipe deletes it. | Today is excluded from the series, so spending today never invalidates the cache. Yesterday joining the series (once a day) or a back-dated edit does. |
| Projection | `spent so far (all kinds, today included) + unpaid bills (overdue included) + max(0, today's forecast − variable spent today) + forecast for each later day of the cycle`. | Spells out how a part-spent today is handled. |
| Coverage (P10–P90) | Measured in every backtest (`montecarlo.interval_hit`, seeded by the origin) and shown per model on the leaderboard. Result: 68–73% (EVALUATION.md). | — |
| Synthetic personas | The two profiles built in Phase 2: `student`, `young_professional`. | The third persona was not built; it can be added later. |

**A property of the metric worth knowing.** Over a horizon that is a whole number of weeks (7 or 14 days):
- "Same as last week" predicts exactly the same *total* as the 7-day average.
- "Weekday average" predicts exactly the same total as the 28-day average.

Their daily shapes differ, but their totals, and therefore their cumulative MAE, are identical. So the leaderboard shows them tied. Ties are broken by fewer parameters, then by name. Weekday-aware models only change the total when the days left in a cycle are not a whole number of weeks.


## Implementation notes (Phase 3B, as built)

Code: `backend/app/domain/forecast/montecarlo.py`; `CycleOutlook` in `app/services/forecasting.py` (shared with the Phase 4 simulator).

| Topic | As built | Why it differs from §4.6 (if it does) |
|---|---|---|
| Where it appears | `range` in `GET /forecast/current`: P10/P50/P90 of the cycle total, a fan point per remaining day, `overrun_probability`, `runway` (early = P10, median, late = P90 crossing date), `coverage`, `note`. `null` at tier 0. | — |
| Badges | `range` from tier 1, plus `overrun_probability` when a budget is set. Never at tier 0. | — |
| Today | Each path's today = max(0, draw − variable already spent today), the same rule as the point forecast. | Spells it out. |
| Runway quantiles | `inverted_cdf` on the first-crossing day, with "never" sorted after the last day, so a quantile is either a real day or `null` (does not go over). | Interpolating between a day and "never" is meaningless. |
| Low coverage | Kept single-day draws; 7-day blocks were measured and were worse (D18). The user's own coverage is shown with every range. | §4.6 step 7 planned blocks below 70%. |
| Version | Backtest version `3b.1` (coverage added), so cached runs are recomputed once. | — |


## Implementation notes (Phase 4, as built)

Code: `backend/app/domain/simulator.py` (rules), `app/services/simulator.py`, `POST /simulate/purchase`; app: `mobile/src/app/(app)/(tabs)/simulator.tsx`, `src/features/simulator/`.

| Topic | As built | Why it differs from §4.7 (if it does) |
|---|---|---|
| Central number | The model's point forecast (the same `projected_total` Home and `/forecast/current` show), not the Monte Carlo P50. | §4.6's own rule: never two different "expected" numbers on screen. The P50 sits a little below the mean because spending is right-skewed. |
| Planned date | Today up to the end of the current cycle (`422 planned_date_out_of_cycle` otherwise). Today = spent now; a later day = set aside like a bill. | Beyond the cycle, "earliest date it fits" answers the question. |
| Safe to spend | `daily_allowance` before/after = what each remaining day gets with the purchase counted; `left_today` before/after from the D1 ledger. | Shows both "today" and "per day" effects. |
| Earliest date | Checked per cycle (the day within a cycle does not change its total). With income: income − spending, **accumulated** from this cycle, must cover the savings contributions at every cycle end from the purchase on, so unspent money carries over. Without income: that cycle's projected spend + price ≤ its budget. Future cycles = bills due + the model's daily forecast continued. | §4.7 did not say whether leftovers carry over. They do, in real life. |
| Statuses | `fits_now`, `fits_later` (cycle start), `not_within_horizon`, `already_short` (fails even without the purchase), `no_plan`. | Separates "this purchase doesn't fit" from "nothing fits". |
| Verdict | `over_budget` if projected + price > budget; `tight` if overrun chance ≥ 25% or it eats savings; else `fits`; `no_budget` without one. The headline states numbers, never advice. | — |
| Days of food | Food category spend over the last 30 complete days (fewer for new users, at least 7). | — |
