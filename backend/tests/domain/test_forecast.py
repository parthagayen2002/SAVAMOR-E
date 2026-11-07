from datetime import date, timedelta

import numpy as np
import pytest

from app.domain.forecast.backtest import (
    MIN_RELIABLE_ORIGINS,
    TIER_CONFIG,
    BacktestConfig,
    ModelScore,
    _select,
    origins_for,
    run_backtest,
)
from app.domain.forecast.engine import (
    BacktestSummary,
    allowed_badges,
    label_for,
    note_for,
    predict,
)
from app.domain.forecast.models import BASELINE, MODELS, ModelFailure, ModelSpec, candidates_for
from app.domain.forecast.series import build_series, tier_for, unlock_in_days

TODAY = date(2026, 11, 4)  # a Wednesday


def weekly_series(days: int, seed: int = 0) -> np.ndarray:
    """Weekdays ≈ ₹150, weekends ≈ ₹900, with noise; starts on a Monday."""
    rng = np.random.default_rng(seed)
    base = np.array([150, 150, 150, 150, 150, 900, 900]) * 100.0
    return np.array([base[i % 7] for i in range(days)]) * rng.lognormal(0, 0.15, days)


# ---------- series and tiers ----------


def test_series_starts_at_first_spend_ends_yesterday_and_zero_fills():
    rows = [
        (date(2026, 10, 30), 100),
        (date(2026, 10, 30), 50),
        (date(2026, 11, 1), 70),
        (TODAY, 999),  # today is in progress → excluded
        (TODAY + timedelta(days=1), 999),  # future-dated → excluded
    ]
    s = build_series(rows, TODAY)
    assert s.first == date(2026, 10, 30) and s.last == date(2026, 11, 3)
    assert s.values.tolist() == [150, 0, 70, 0, 0]
    assert s.history_days == 5 and s.first_weekday == 4  # Friday
    assert s.head(2).values.tolist() == [150, 0]


def test_empty_series():
    s = build_series([(TODAY, 500)], TODAY)
    assert s.first is None and s.last is None and s.history_days == 0


def test_fingerprint_changes_with_any_value():
    a = build_series([(date(2026, 11, 1), 100)], TODAY)
    b = build_series([(date(2026, 11, 1), 101)], TODAY)
    assert a.fingerprint("v") != b.fingerprint("v")
    assert a.fingerprint("v") == build_series([(date(2026, 11, 1), 100)], TODAY).fingerprint("v")
    assert a.fingerprint("v") != a.fingerprint("w")


@pytest.mark.parametrize(
    "days,tier,unlock",
    [(0, 0, 14), (13, 0, 1), (14, 1, 46), (59, 1, 1), (60, 2, None), (400, 2, None)],
)
def test_tiers(days, tier, unlock):
    assert tier_for(days) == tier
    assert unlock_in_days(days) == unlock


def test_candidates_per_tier():
    assert [m.name for m in candidates_for(0)] == [BASELINE]
    tier1 = {m.name for m in candidates_for(1)}
    assert BASELINE in tier1 and not tier1 & {"holt_winters_7", "sarima"}
    assert {m.name for m in candidates_for(2)} == set(MODELS)
    # Every candidate can be fitted at its tier's first origin (fair comparison, §4.4).
    for tier, cfg in TIER_CONFIG.items():
        assert all(m.min_train <= cfg.min_train for m in candidates_for(tier))


# ---------- models ----------


@pytest.mark.parametrize("name", list(MODELS))
def test_every_model_returns_h_non_negative_values(name):
    y = weekly_series(70)
    f = MODELS[name].forecast(y, 14, 0)
    assert f.shape == (14,) and np.all(f >= 0) and np.all(np.isfinite(f))


@pytest.mark.parametrize("name", [m for m in MODELS if MODELS[m].min_train > 1])
def test_models_refuse_too_short_history(name):
    with pytest.raises(ModelFailure):
        MODELS[name].forecast(np.ones(MODELS[name].min_train - 1), 7, 0)


def test_known_answers_for_simple_models():
    y = np.arange(1, 36, dtype=float)  # 35 days, Monday start
    assert MODELS[BASELINE].forecast(y, 2, 0).tolist() == [y[-28:].mean()] * 2
    assert MODELS["ma_7"].forecast(y, 1, 0).tolist() == [32.0]
    assert MODELS["seasonal_naive_7"].forecast(y, 8, 0).tolist() == [29, 30, 31, 32, 33, 34, 35, 29]
    # Weekday average: the next day is a Monday (35 days after a Monday) → Mondays 8, 15, 22, 29.
    assert MODELS["dow_mean"].forecast(y, 1, 0).tolist() == [18.5]


def test_dow_mean_forecasts_each_day_from_the_same_weekday_in_the_last_4_weeks():
    y = weekly_series(30)
    f = MODELS["dow_mean"].forecast(y, 7, 0)
    window = np.arange(len(y) - 28, len(y))
    for i in range(7):
        same_weekday = window[(window - (len(y) + i)) % 7 == 0]
        assert f[i] == pytest.approx(y[same_weekday].mean())
    assert f[(5 - len(y)) % 7] > 3 * f[(0 - len(y)) % 7]  # Saturdays well above Mondays


def test_croston_on_a_regular_intermittent_series():
    y = np.array([100.0, 0.0] * 100)  # ₹1 every other day
    f = MODELS["croston"].forecast(y, 3, 0)
    assert np.allclose(f, (1 - 0.1 / 2) * 100 / 2, rtol=0.01)  # SBA: size / gap, bias-corrected
    assert MODELS["croston"].forecast(np.zeros(10), 3, 0).tolist() == [0, 0, 0]


@pytest.mark.parametrize("name", ["holt_winters_7", "sarima", "dow_mean", "seasonal_naive_7"])
def test_seasonal_models_beat_the_flat_average_on_daily_shape(name):
    y = weekly_series(84, seed=3)
    actual = weekly_series(98, seed=3)[84:]
    flat = np.abs(MODELS[BASELINE].forecast(y, 14, 0) - actual).mean()
    assert np.abs(MODELS[name].forecast(y, 14, 0) - actual).mean() < 0.6 * flat


# ---------- backtest ----------


def test_origins_end_at_latest_possible_and_are_capped():
    cfg = BacktestConfig(min_train=7, horizon=7, step=1, max_origins=30)
    assert origins_for(13, cfg) == []
    assert origins_for(14, cfg) == [7]
    assert origins_for(20, cfg) == list(range(7, 14))
    many = origins_for(200, cfg)
    assert len(many) == 30 and many[-1] == 193 and many == sorted(many)
    stepped = origins_for(100, BacktestConfig(28, 14, 2, 30))
    assert stepped[-1] == 86 and all(b - a == 2 for a, b in zip(stepped, stepped[1:], strict=False))


def test_backtest_scores_every_model_on_the_same_origins():
    r = run_backtest(weekly_series(100), 0, tier=2)
    assert len(r.origins) == 30  # (100 − 14 − 28) / 2 + 1 = 30, the cap
    assert {s.name for s in r.scores} == set(MODELS)
    for o in r.origins:
        assert set(r.forecasts[o]) == set(MODELS)
        assert all(f.shape == (14,) for f in r.forecasts[o].values())
    maes = [round(s.cum_mae, 3) for s in r.scores]
    assert maes == sorted(maes)  # ranked best first (sub-paisa float noise counts as a tie)


def test_backtest_metric_is_error_of_the_horizon_total():
    y = np.full(40, 100.0)
    y[-7:] = 200.0  # the last week doubles
    r = run_backtest(y, 0, tier=1, models=[MODELS[BASELINE]])
    o = r.origins[-1]
    s = r.score(BASELINE)
    expected_last = abs(r.forecasts[o][BASELINE].sum() - y[o : o + 7].sum())
    errors = [abs(r.forecasts[x][BASELINE].sum() - y[x : x + 7].sum()) for x in r.origins]
    assert s.cum_mae == pytest.approx(np.mean(errors))
    assert errors[-1] == pytest.approx(expected_last)
    assert s.bias < 0  # it under-forecast the jump


def test_leakage_guard_future_data_never_changes_past_forecasts():
    """Changing any data after an origin must not change that origin's forecast (§4.4)."""
    y = weekly_series(90, seed=5)
    base = run_backtest(y, 0, tier=2)
    cut = base.origins[12]
    tampered = y.copy()
    tampered[cut:] = tampered[cut:] * 7 + 12345
    after = run_backtest(tampered, 0, tier=2)
    for o in base.origins:
        if o <= cut:
            # The same models have a forecast (a later failure mustn't remove an earlier one) ...
            assert after.forecasts[o].keys() == base.forecasts[o].keys()
            # ... and every one of them is unchanged.
            for name in base.forecasts[o]:
                np.testing.assert_allclose(after.forecasts[o][name], base.forecasts[o][name])


def test_a_late_sarima_failure_keeps_its_earlier_forecasts(monkeypatch):
    """Seen on Linux CI: one SARIMA fit failed at a late origin and wiped all its forecasts."""
    from app.domain.forecast import models as forecast_models

    y = weekly_series(90, seed=5)
    base = run_backtest(y, 0, tier=2)
    cut = base.origins[12]
    real_quiet = forecast_models._quiet

    def fails_after_cut(fit):
        res = real_quiet(fit)
        if getattr(res, "nobs", 0) > cut:
            raise ModelFailure("simulated numerical failure")
        return res

    monkeypatch.setattr(forecast_models, "_quiet", fails_after_cut)
    after = run_backtest(y, 0, tier=2)
    early = [o for o in base.origins if o <= cut]
    # SARIMA's numerics differ by platform (on Linux CI it can fail at an early origin too), so
    # compare origin by origin: what existed before the cut is exactly what still exists.
    kept = [o for o in early if "sarima" in base.forecasts[o]]
    assert kept, "SARIMA should have fitted at some early origins"
    for o in early:
        assert ("sarima" in after.forecasts[o]) == ("sarima" in base.forecasts[o])
    for o in kept:
        np.testing.assert_allclose(after.forecasts[o]["sarima"], base.forecasts[o]["sarima"])
    assert all("sarima" not in after.forecasts[o] for o in base.origins if o > cut)
    sarima = next(s for s in after.scores if s.name == "sarima")
    assert sarima.failures == len(base.origins) - len(kept) and sarima.cum_mae is None


def test_a_failing_model_is_ranked_last_and_never_selected():
    def broken(y, h, wd):
        raise ModelFailure("boom")

    bad = ModelSpec("broken", "Broken", 1, 1, 9, "", broken)
    r = run_backtest(weekly_series(40), 0, tier=1, models=[MODELS[BASELINE], bad])
    assert r.scores[-1].name == "broken" and r.scores[-1].cum_mae is None
    assert r.scores[-1].failures == len(r.origins)
    assert r.selected == BASELINE


def score(name, mae):
    return ModelScore(name, mae, mae, 0.0)


def test_selection_rules():
    ranked = [score("sarima", 100.0), score(BASELINE, 104.0), score("ses", 120.0)]
    assert _select(ranked, 30) == (BASELINE, "baseline_within_margin")  # within 5%
    ranked = [score("sarima", 100.0), score(BASELINE, 106.0)]
    assert _select(ranked, 30) == ("sarima", "lowest_error")
    assert _select([score(BASELINE, 90.0), score("ses", 100.0)], 30) == (BASELINE, "lowest_error")
    assert _select(ranked, MIN_RELIABLE_ORIGINS - 1) == (BASELINE, "not_enough_origins")


def test_short_tier_1_history_falls_back_to_the_baseline():
    r = run_backtest(weekly_series(16), 0, tier=1)
    assert len(r.origins) == 3 and r.selected == BASELINE and not r.reliable


def test_backtest_rejects_tier_0():
    with pytest.raises(ValueError):
        run_backtest(np.ones(10), 0, tier=0)


# ---------- engine: what the API may say ----------


def summary_for(y, tier):
    return BacktestSummary.from_result(run_backtest(y, 0, tier), computed_at="2026-11-04T06:30:00")


def test_labels_badges_and_notes():
    assert label_for(0, 0, None) == "No spending history yet"
    assert label_for(0, 1, None) == "Rough estimate · based on 1 day"
    assert label_for(0, 10, None) == "Rough estimate · based on 10 days"
    assert note_for(0, 10, None) == "Based on your average so far. Forecast unlocks in 4 days."
    assert allowed_badges(0, None) == ["rough_estimate"]

    s2 = summary_for(weekly_series(90), 2)
    assert label_for(2, 90, s2) == "Forecast · best of 9 models"
    assert allowed_badges(2, s2) == ["forecast", "backtested", "range", "leaderboard"]
    assert allowed_badges(2, s2, has_budget=True) == [
        "forecast",
        "backtested",
        "range",
        "overrun_probability",
        "leaderboard",
    ]
    assert allowed_badges(0, None, has_budget=True) == ["rough_estimate"]  # never at tier 0

    s1 = summary_for(weekly_series(30), 1)
    assert label_for(1, 30, s1) == f"Forecast · {MODELS[s1.selected].display_name}"

    short = summary_for(weekly_series(16), 1)
    assert "backtested" not in allowed_badges(1, short)
    assert note_for(1, 16, short).startswith("Not enough history")


def test_summary_round_trips_through_json():
    s = summary_for(weekly_series(40), 1)
    assert BacktestSummary.from_json(s.to_json()) == s


def test_predict_handles_empty_history_and_zero_horizon():
    empty = build_series([], TODAY)
    assert predict(empty, BASELINE, 3).tolist() == [0, 0, 0]
    assert predict(empty, BASELINE, 0).tolist() == []


def test_identical_totals_tie_and_the_tie_goes_to_the_simpler_or_alphabetical_model():
    """Over whole weeks "same as last week" adds up to exactly 7 × the 7-day average, and the
    weekday average to the 28-day average, so float noise must not split those ties."""
    r = run_backtest(weekly_series(100, seed=9), 0, tier=2)
    names = [s.name for s in r.scores]
    assert r.score("ma_7").cum_mae == pytest.approx(r.score("seasonal_naive_7").cum_mae)
    assert names.index("seasonal_naive_7") == names.index("ma_7") + 1
    assert r.score("dow_mean").cum_mae == pytest.approx(r.score(BASELINE).cum_mae)
    assert names.index("dow_mean") == names.index(BASELINE) + 1  # baseline is simpler
