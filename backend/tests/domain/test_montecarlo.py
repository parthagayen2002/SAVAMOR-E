"""Bootstrap Monte Carlo (docs/FORECASTING.md §4.6): strata, recentring, the range, the overrun
probability, the runway date, common random numbers and backtest coverage."""

from datetime import date, timedelta

import numpy as np
import pytest

from app.domain.forecast.backtest import run_backtest
from app.domain.forecast.montecarlo import (
    POOL_DAYS,
    CycleSimulation,
    bootstrap_days,
    interval_hit,
    recentre,
    seed_for,
    simulate_cycle,
    strata,
    summarise,
)

MONDAY = date(2026, 11, 2)


def weekday_weekend(days: int, weekday=100.0, weekend=500.0) -> np.ndarray:
    """Starts on a Monday; every weekday costs `weekday`, every weekend day `weekend`."""
    return np.array([weekend if i % 7 >= 5 else weekday for i in range(days)])


def sim(y, *, days_left=7, forecast=None, variable_today=0, spent=0, bills=(), extra=(), seed=1):
    forecast = np.full(days_left, 100.0) if forecast is None else forecast
    return simulate_cycle(
        y=y,
        first_weekday=0,
        tier=1,
        today=MONDAY,
        days_left=days_left,
        model_forecast=forecast,
        variable_today=variable_today,
        spent_so_far=spent,
        bills=list(bills),
        extra=list(extra),
        seed=seed,
        n_paths=500,
    )


def test_seed_is_stable_per_user_and_day():
    assert seed_for("u1", MONDAY) == seed_for("u1", MONDAY)
    assert seed_for("u1", MONDAY) != seed_for("u2", MONDAY)
    assert seed_for("u1", MONDAY) != seed_for("u1", MONDAY + timedelta(days=1))
    assert 0 <= seed_for("u1", MONDAY) < 2**63


def test_strata_weekday_weekend_in_tier_1_and_exact_weekday_in_tier_2():
    wd = np.arange(56) % 7
    by_dow, keys = strata(wd, tier=1)
    assert not by_dow and set(keys[:5]) == {0} and set(keys[5:7]) == {1}
    by_dow, keys = strata(wd, tier=2)
    assert by_dow and np.array_equal(keys, wd)
    # Tier 2 but only 3 Sundays in the pool: back to weekday / weekend.
    assert not strata(np.arange(21) % 7, tier=2)[0]


def test_draws_respect_weekends_and_use_only_the_last_56_days():
    y = weekday_weekend(28)
    rng = np.random.default_rng(0)
    draws = bootstrap_days(y, 0, [0, 1, 5, 6], tier=1, rng=rng, n_paths=200)
    assert set(draws[:, 0]) == {100.0} and set(draws[:, 2]) == {500.0}

    old = np.full(100, 9_999.0)  # older than the pool: must never be drawn
    y = np.concatenate([old, weekday_weekend(POOL_DAYS)])
    draws = bootstrap_days(y, 0, list(range(7)), tier=2, rng=rng, n_paths=300)
    assert draws.max() <= 500.0


def test_a_stratum_missing_from_the_pool_falls_back_to_all_days():
    y = np.array([100.0, 200.0, 300.0])  # Mon–Wed only: no weekend yet
    draws = bootstrap_days(y, 0, [5], tier=1, rng=np.random.default_rng(0), n_paths=300)
    assert set(draws[:, 0]) == {100.0, 200.0, 300.0}


def test_recentre_matches_the_model_total_and_skips_all_zero_pools():
    paths = np.array([[1.0, 1.0], [3.0, 3.0]])  # mean total 4
    assert recentre(paths, 8.0).sum(axis=1).mean() == pytest.approx(8.0)
    zeros = np.zeros((3, 2))
    assert np.array_equal(recentre(zeros, 50.0), zeros)


def test_cycle_simulation_centres_on_the_model_and_adds_spent_and_bills():
    rng = np.random.default_rng(3)
    y = rng.gamma(2.0, 100.0, 60)
    forecast = np.full(10, 250.0)
    s = sim(y, days_left=10, forecast=forecast, spent=5_000, bills=[(MONDAY + timedelta(3), 700)])
    assert s.totals.shape == (500, 10)
    assert s.final.mean() == pytest.approx(5_000 + 700 + 2_500)
    assert np.all(np.diff(s.totals, axis=1) >= 0)  # cumulative never goes down


def test_spent_today_is_taken_off_today_and_overdue_bills_land_today():
    y = np.full(20, 100.0)
    s = sim(y, days_left=3, variable_today=150, bills=[(MONDAY - timedelta(5), 999)])
    # Today: max(0, 100 − 150) = 0 variable + the overdue bill; later days 100 each.
    assert set(s.totals[:, 0]) == {999.0}
    assert set(s.final) == {999.0 + 200.0}


def test_same_seed_same_numbers_and_a_purchase_shifts_every_path_equally():
    rng = np.random.default_rng(5)
    y = rng.gamma(1.5, 120.0, 45)
    before = sim(y, seed=42)
    again = sim(y, seed=42)
    assert np.array_equal(before.totals, again.totals)
    assert not np.array_equal(before.totals, sim(y, seed=43).totals)

    after = sim(y, seed=42, extra=[(MONDAY + timedelta(2), 1_000)])
    diff = after.totals - before.totals
    assert np.allclose(diff[:, :2], 0) and np.allclose(diff[:, 2:], 1_000)


def test_summary_quantiles_overrun_probability_and_runway():
    days = [MONDAY + timedelta(i) for i in range(3)]
    # 10 paths: path k spends k*10 per day. Budget 150 → paths with k*30 > 150 (k ≥ 6) overrun.
    totals = np.array([[k * 10.0, k * 20.0, k * 30.0] for k in range(10)])
    r = summarise(CycleSimulation(days, totals), budget=150)
    assert r.p10_total <= r.p50_total <= r.p90_total
    assert r.fan[-1] == (days[-1], r.p10_total, r.p50_total, r.p90_total)
    assert r.overrun_probability == 0.4
    early, median, late = r.runway
    assert early == days[1]  # P10 path (k = 9) goes over on day 2 (180 > 150)
    assert median is None and late is None  # most paths never go over

    no_budget = summarise(CycleSimulation(days, totals), budget=None)
    assert no_budget.overrun_probability is None and no_budget.runway is None


def test_already_over_budget_means_certain_overrun_from_today():
    days = [MONDAY, MONDAY + timedelta(1)]
    r = summarise(CycleSimulation(days, np.array([[200.0, 210.0], [205.0, 300.0]])), budget=100)
    assert r.overrun_probability == 1.0 and r.runway == (MONDAY, MONDAY, MONDAY)


def test_interval_hit_uses_each_models_own_centre():
    y = np.random.default_rng(1).gamma(2.0, 100.0, 40)
    hits = interval_hit(y, 0, list(range(7)), 1, {"low": 10.0, "right": 1_400.0}, 1_400.0, seed=0)
    assert hits == {"low": False, "right": True}


def test_backtest_reports_reproducible_coverage_between_0_and_1():
    rng = np.random.default_rng(11)
    y = rng.gamma(2.0, 100.0, 90) * np.array([1, 1, 1, 1, 1, 2.5, 2.5] * 13)[:90]
    a = run_backtest(y, 0, 2)
    b = run_backtest(y, 0, 2)
    assert [s.coverage for s in a.scores] == [s.coverage for s in b.scores]
    assert all(0.0 <= s.coverage <= 1.0 for s in a.scores if s.ok)
    # On a stable series the baseline's range should hold the real total most of the time.
    assert a.score("naive_mean_28").coverage >= 0.6
