# SpendAhead — Evaluation (Phases 3A–3C)

Evidence behind the forecasting claims ([FORECASTING.md](FORECASTING.md) §4.8). Every number on this page comes from the command below and can be reproduced exactly.

```bash
cd backend
uv run python -m app.cli evaluate-forecasts --users 50 --days 120 --seed 1000   # prints the tables below (~2 min)
```

## Method

- **Users:** 50 synthetic users per profile (`student`, `young_professional`), seeds 1000–1049, each with 120 days of history ending 3 Nov 2026. They come from the Phase 2 generator: weekday/weekend patterns, payday bump and month-end squeeze, Diwali, zero-spend days and one-offs.
- **Series:** daily *variable* spending only, zero-filled, ending yesterday. This is the same code path as production (`build_series`).
- **Backtest:** the production `run_backtest`, run twice per user.
  - **Tier 1:** only the first 45 days of history. 7-day horizon, origins every day, the last 30 origins, 7 candidate models.
  - **Tier 2:** the full history. 14-day horizon, origins every 2nd day, the last 30 origins, all 9 models.
- **Metric:** the error of the 7- or 14-day *total* in rupees, averaged over the user's 30 origins. The tables show the **median across users**, because spending scale differs a lot between users.
- **Other columns:**
  - **Skill vs baseline** = 1 − error ÷ simple-average error, per user. Positive means better than the simple 28-day average.
  - **Error as % of actual** = error ÷ the user's average actual total over the horizon.
  - **Selected** counts how often the production rules picked each model, including the 5% "keep it simple" rule.
  - **P10–P90 coverage** (Phase 3B): at every origin, the production bootstrap resamples the 56 days *before* the origin, recentres on the model's forecast, and checks whether the real total landed between P10 and P90. A well-calibrated range does so about 80% of the time. The column is the mean across users; the line under each table gives the coverage of the model each user was actually given, plus the same with 7-day blocks.

## What the numbers say

1. **With 45 days of history, nothing reliably beats the simple average.**
   - Students: the simple average has the lowest median error, ₹583 on a typical ₹1,416 week (41%).
   - Professionals: the weekday average is ₹1,529 against ₹1,534, a 0.3% difference.
   - The app selected the simple average for 26 of 50 students and 36 of 50 professionals.
   - So at tier 1 the app mostly shows "Forecast · Simple average (28 days)". That is the honest outcome.
2. **With 120 days, the statistical models earn their place, but the gains are modest.**
   - SARIMA has the lowest median error in both profiles: ₹779 vs ₹791 for students, and ₹2,213 vs ₹2,454 for professionals.
   - Its mean skill is +6.5% and +8.3%, and it beats the simple average for 40 and 42 of 50 users.
   - Exponential smoothing is a close second (+4.5% and +6.4%).
3. **The best forecasts are still about 26–30% off the 14-day total.** Personal spending is noisy, which is why the app shows a range (P10–P90) and never a single guaranteed number.
4. **One week of history is too little.** The 7-day average and "same as last week" are the worst models at tier 2, 40–49% worse than the simple average.
5. **No single model wins for everyone.** At tier 2 SARIMA was selected for 15 of 50 students and 17 of 50 professionals. Every other user got a different model, which justifies choosing per user.
6. **No systematic bias.** Median biases are small next to the totals, for example −₹207 on a typical ₹8,752 for SARIMA (professional).
7. **The ranges are too narrow: they hold the real total 68–73% of the time, not 80%.**
   - Coverage of the model each user got: students 69% (45 days) and 68% (120 days); professionals 72% and 73%.
   - Why: the bootstrap reproduces day-to-day ups and downs around the model's centre, but not the chance that the centre itself is off (a pay rise, a trip, a new habit).
   - FORECASTING.md §4.6 planned a 7-day block bootstrap if coverage fell under 70%. Measured, it does **not** help: 56% and 60% with 45 days (fewer distinct blocks to draw from) and 69–71% with 120 days.
   - So the app keeps single-day draws and **shows each user their own measured coverage** next to the range ("ranges like this held the real total 73% of the time"). Widening the range by the model's own past errors is the next step (see Limitations).
8. **Exact ties are expected.** Over 7- or 14-day horizons:
   - "Same as last week" adds up to the same total as the 7-day average.
   - The weekday average (with a full 28-day window) adds up to the same total as the simple average.
   - Ties are broken in favour of the simpler model (see FORECASTING.md, implementation notes).

## Limitations

- These are **synthetic users from our own generator**. Its weekly and payday patterns are what the seasonal models can learn. Real users are likely noisier, so real gains over the simple average may be smaller. This evaluation shows the pipeline is correct and honest. It is not proof of real-world accuracy.
- Only two profiles. Each user is evaluated at one point in time (3 Nov 2026), with no further rolling over calendar seasons.
- Interval coverage is below target (above). A likely fix is to add the model's own backtest errors to the spread (e.g. scale each path by a resampled past "actual ÷ forecast" ratio). It would need its own chronological check, so it is left for later rather than tuned on these same users.
- The overrun probability inherits the narrow range: treat "20% chance of going over" as "at least roughly 1 in 5".

## Results (generated)

Generated by `uv run python -m app.cli evaluate-forecasts --users 50 --days 120 --seed 1000`. Same command, same numbers.

### student · tier 1 (first 45 days of history, 7-day horizon)

- Users: 50; origins per user: 30–30
- Typical actual 7-day variable spend: ₹1,416 (median across users); zero-spend days: 17%

| Rank | Model | Median error of the total | Error as % of actual | Mean skill vs baseline | Beats baseline | Median bias | P10–P90 coverage | Lowest error (users) | Selected (users) |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | Simple average (28 days) (`naive_mean_28`) | ₹583 | 41% | +0.0% | — | ₹-8 | 67% | 5 | 26 |
| 2 | Weekday average (`dow_mean`) | ₹587 | 41% | +0.6% | 27/50 | ₹-4 | 68% | 12 | 3 |
| 3 | 14-day average (`ma_14`) | ₹591 | 42% | -4.7% | 18/50 | ₹1 | 65% | 9 | 7 |
| 4 | Croston (intermittent) (`croston`) | ₹620 | 41% | -4.4% | 19/50 | ₹-75 | 65% | 15 | 10 |
| 5 | Exponential smoothing (`ses`) | ₹622 | 44% | -7.8% | 18/50 | ₹28 | 65% | 8 | 3 |
| 6 | 7-day average (`ma_7`) | ₹681 | 48% | -21.0% | 7/50 | ₹33 | 59% | 1 | 1 |
| 7 | Same as last week (`seasonal_naive_7`) | ₹681 | 48% | -21.0% | 7/50 | ₹33 | 59% | 1 | 0 |

Selection reasons: baseline_within_margin: 21, lowest_error: 29.

P10–P90 coverage of the model each user actually got (target about 80%): **69%** with single-day draws (what the app uses); 56% with 7-day blocks.

### student · tier 2 (up to 120 days of history, 14-day horizon)

- Users: 50; origins per user: 30–30
- Typical actual 14-day variable spend: ₹2,602 (median across users); zero-spend days: 18%

| Rank | Model | Median error of the total | Error as % of actual | Mean skill vs baseline | Beats baseline | Median bias | P10–P90 coverage | Lowest error (users) | Selected (users) |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | SARIMA (weekly) (`sarima`) | ₹779 | 30% | +6.5% | 40/50 | ₹130 | 68% | 16 | 15 |
| 2 | Exponential smoothing (`ses`) | ₹781 | 29% | +4.5% | 36/50 | ₹143 | 66% | 8 | 7 |
| 3 | Simple average (28 days) (`naive_mean_28`) | ₹791 | 31% | +0.0% | — | ₹-8 | 61% | 4 | 10 |
| 4 | Weekday average (`dow_mean`) | ₹791 | 31% | +0.0% | 0/50 | ₹-8 | 61% | 4 | 0 |
| 5 | Holt-Winters (weekly) (`holt_winters_7`) | ₹800 | 31% | +1.8% | 31/50 | ₹70 | 65% | 11 | 9 |
| 6 | Croston (intermittent) (`croston`) | ₹816 | 33% | -1.6% | 26/50 | ₹-78 | 61% | 10 | 8 |
| 7 | 14-day average (`ma_14`) | ₹893 | 38% | -15.0% | 10/50 | ₹-23 | 55% | 1 | 1 |
| 8 | 7-day average (`ma_7`) | ₹1,066 | 44% | -39.8% | 5/50 | ₹-17 | 47% | 0 | 0 |
| 9 | Same as last week (`seasonal_naive_7`) | ₹1,066 | 44% | -39.8% | 5/50 | ₹-17 | 47% | 0 | 0 |

Selection reasons: baseline_within_margin: 6, lowest_error: 44.

P10–P90 coverage of the model each user actually got (target about 80%): **68%** with single-day draws (what the app uses); 69% with 7-day blocks.

### young_professional · tier 1 (first 45 days of history, 7-day horizon)

- Users: 50; origins per user: 30–30
- Typical actual 7-day variable spend: ₹4,261 (median across users); zero-spend days: 15%

| Rank | Model | Median error of the total | Error as % of actual | Mean skill vs baseline | Beats baseline | Median bias | P10–P90 coverage | Lowest error (users) | Selected (users) |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | Weekday average (`dow_mean`) | ₹1,529 | 39% | -0.0% | 24/50 | ₹-70 | 70% | 13 | 2 |
| 2 | Simple average (28 days) (`naive_mean_28`) | ₹1,534 | 40% | +0.0% | — | ₹-59 | 70% | 11 | 36 |
| 3 | Croston (intermittent) (`croston`) | ₹1,616 | 41% | -5.8% | 16/50 | ₹-309 | 67% | 15 | 8 |
| 4 | 14-day average (`ma_14`) | ₹1,713 | 42% | -8.9% | 10/50 | ₹7 | 65% | 3 | 3 |
| 5 | Exponential smoothing (`ses`) | ₹1,754 | 44% | -8.5% | 17/50 | ₹92 | 68% | 7 | 0 |
| 6 | 7-day average (`ma_7`) | ₹1,880 | 51% | -27.3% | 4/50 | ₹-8 | 59% | 1 | 1 |
| 7 | Same as last week (`seasonal_naive_7`) | ₹1,880 | 51% | -27.3% | 4/50 | ₹-8 | 59% | 1 | 0 |

Selection reasons: baseline_within_margin: 25, lowest_error: 25.

P10–P90 coverage of the model each user actually got (target about 80%): **72%** with single-day draws (what the app uses); 60% with 7-day blocks.

### young_professional · tier 2 (up to 120 days of history, 14-day horizon)

- Users: 50; origins per user: 30–30
- Typical actual 14-day variable spend: ₹8,752 (median across users); zero-spend days: 16%

| Rank | Model | Median error of the total | Error as % of actual | Mean skill vs baseline | Beats baseline | Median bias | P10–P90 coverage | Lowest error (users) | Selected (users) |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | SARIMA (weekly) (`sarima`) | ₹2,213 | 26% | +8.3% | 42/50 | ₹-207 | 71% | 18 | 17 |
| 2 | Exponential smoothing (`ses`) | ₹2,242 | 27% | +6.4% | 38/50 | ₹-194 | 70% | 14 | 12 |
| 3 | Holt-Winters (weekly) (`holt_winters_7`) | ₹2,419 | 28% | +4.5% | 36/50 | ₹-64 | 69% | 9 | 7 |
| 4 | Simple average (28 days) (`naive_mean_28`) | ₹2,454 | 29% | +0.0% | — | ₹-92 | 65% | 5 | 11 |
| 5 | Weekday average (`dow_mean`) | ₹2,454 | 29% | +0.0% | 0/50 | ₹-92 | 65% | 5 | 0 |
| 6 | Croston (intermittent) (`croston`) | ₹2,620 | 30% | -4.5% | 24/50 | ₹-462 | 61% | 3 | 2 |
| 7 | 14-day average (`ma_14`) | ₹2,813 | 33% | -15.9% | 13/50 | ₹-69 | 59% | 1 | 1 |
| 8 | 7-day average (`ma_7`) | ₹3,776 | 43% | -49.2% | 3/50 | ₹-17 | 48% | 0 | 0 |
| 9 | Same as last week (`seasonal_naive_7`) | ₹3,776 | 43% | -49.2% | 3/50 | ₹-18 | 48% | 0 | 0 |

Selection reasons: baseline_within_margin: 6, lowest_error: 44.

P10–P90 coverage of the model each user actually got (target about 80%): **73%** with single-day draws (what the app uses); 71% with 7-day blocks.

---

## Anomaly detection (Phase 3C)

```bash
cd backend
uv sync --group dev        # scikit-learn is a dev-only dependency
uv run python -m app.cli evaluate-anomalies --users 50 --days 120 --seed 2000   # ~20 s
```

### Method

- **Users:** 50 synthetic users per profile, seeds 2000–2049, each with 120 days of history.
- **Ground truth:** 5 fake purchases are planted per user in the last 60 days. Each copies a real shop of a frequent category and costs that shop's median amount × 3–10.
- **Judged:** every day-to-day purchase in those 60 days, about 6,600 per profile, planted ones included.
- **Precision:** of the purchases a method flagged, how many were planted. **Recall:** of the planted purchases, how many were flagged.
- **False alarms per user per month:** flagged purchases that were not planted. Many of these are genuinely large purchases from the generator's own heavy tail (a ₹600 Uber ride when the usual is ₹150), so precision is a **lower bound**.

### What the numbers say

1. **IsolationForest is not shipped.** With its default setting it raised 8–9 false alarms per user per month at F1 31%. Even when told the true share of anomalies (which no real app could know), its F1 was 41–47%, below the shipped detector's 52–70%. PLAN.md required it to beat MAD before shipping. It didn't.
2. **Comparing with the same shop matters more than the algorithm.** The original plan compared each purchase with its whole category: F1 40–42%, missing 15–28% of planted anomalies. A category mixes ₹20 chai with ₹600 dinners, so the baseline is meaningless. Comparing with the same shop when it has at least 5 earlier purchases (and the category otherwise) raised F1 to 46–58%.
3. **"At least 3× and ₹100 above usual" cuts noise without losing much.** On skewed amounts a z-score above 3.5 can be just 2× the usual. Requiring 3× and ₹100 extra brought false alarms down from 5.4 to 3.7 (students) and from 3.6 to 2.0 (professionals) per user per month. Recall stayed at 86% and 98%, and F1 rose to 52% and 70%.
4. **The app also caps unusual-spend cards at 3 per cycle**, highest z first, so even a noisy month stays readable.

### Results (generated)

Generated by `uv run python -m app.cli evaluate-anomalies --users 50 --days 120 --seed 2000`. Same command, same numbers.

#### student

- Users: 50; purchases judged: 6,661 (last 60 days); planted anomalies: 250 (5 per user, typical amount × 3–10)

| Method | Precision | Recall | F1 | False alarms per user per month |
|---|---:|---:|---:|---:|
| Robust z > 3.5, ≥ 3× and ≥ ₹100 above usual, same shop first · **shipped** | 37% | 86% | 52% | 3.7 |
| Robust z > 3.5, same shop first (no 3× / ₹100 rule) | 31% | 96% | 46% | 5.4 |
| Robust z > 3.5, category only (the original plan) | 27% | 72% | 40% | 4.8 |
| IsolationForest (contamination auto) | 19% | 80% | 31% | 8.3 |
| IsolationForest (told the true anomaly share) | 53% | 34% | 41% | 0.7 |

#### young_professional

- Users: 50; purchases judged: 6,554 (last 60 days); planted anomalies: 250 (5 per user, typical amount × 3–10)

| Method | Precision | Recall | F1 | False alarms per user per month |
|---|---:|---:|---:|---:|
| Robust z > 3.5, ≥ 3× and ≥ ₹100 above usual, same shop first · **shipped** | 55% | 98% | 70% | 2.0 |
| Robust z > 3.5, same shop first (no 3× / ₹100 rule) | 41% | 100% | 58% | 3.6 |
| Robust z > 3.5, category only (the original plan) | 28% | 85% | 42% | 5.5 |
| IsolationForest (contamination auto) | 19% | 86% | 31% | 9.2 |
| IsolationForest (told the true anomaly share) | 61% | 38% | 47% | 0.6 |

IsolationForest is fitted on all 120 days of each category, including the days it is judging, which favours it.
