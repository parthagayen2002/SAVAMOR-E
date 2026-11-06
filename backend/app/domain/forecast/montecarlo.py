"""Bootstrap Monte Carlo: the range, the overrun probability and the runway date (FORECASTING §4.6).

The selected model gives the *centre* (how much day-to-day spending to expect); resampling the
user's own recent days gives the *spread*:

1. Pool: the last 56 days of the variable series (or all of it, if shorter).
2. Strata, so weekends stay weekends: tier 1 splits weekdays / weekend; tier 2 uses the exact
   weekday when every weekday has at least 4 days in the pool.
3. 1,000 paths: each future day draws one past day from its stratum.
4. Recentre: every path is scaled by `model total / mean path total`, so the paths average to
   the model's forecast and the app never shows two different "expected" numbers.
5. Cumulative cycle total per path = spent so far + bills on their due dates + the path.

The seed comes from (user, local date), so the numbers stay put when the app refreshes, and the
purchase simulator reuses it ("common random numbers"): before/after differ only by the purchase.
Known limitation: the range only reflects day-to-day ups and downs, not the chance that the
model's own centre is off, so it tends to be too narrow. The backtest measures this as P10–P90
coverage (target ≈ 80%) and the leaderboard shows it; docs/EVALUATION.md has the numbers.
"""

import hashlib
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta

import numpy as np

N_PATHS = 1000
POOL_DAYS = 56
DOW_MIN_OBS = 4  # per weekday, for exact-weekday strata (tier 2)
LOW, MID, HIGH = 0.10, 0.50, 0.90


def seed_for(user_key: object, day: date) -> int:
    """Stable 63-bit seed from the user and the local date."""
    digest = hashlib.sha256(f"{user_key}:{day.isoformat()}".encode()).digest()
    return int.from_bytes(digest[:8], "big") >> 1


def strata(pool_weekdays: np.ndarray, tier: int) -> tuple[bool, np.ndarray]:
    """(by exact weekday?, stratum key of every pool day)."""
    counts = [np.count_nonzero(pool_weekdays == d) for d in range(7)]
    by_dow = tier >= 2 and min(counts) >= DOW_MIN_OBS
    return by_dow, (pool_weekdays if by_dow else (pool_weekdays >= 5).astype(int))


def bootstrap_days(
    y: np.ndarray,
    first_weekday: int,
    future_weekdays: Sequence[int],
    tier: int,
    rng: np.random.Generator,
    n_paths: int = N_PATHS,
    block: int = 0,
) -> np.ndarray:
    """`n_paths × len(future_weekdays)` daily draws from the user's own recent days.

    `y` is the training history (oldest first) and `first_weekday` the weekday of `y[0]`.
    `block > 0` draws runs of `block` consecutive past days instead of single days (a block
    bootstrap). The app does not use it: on the synthetic users it covered *fewer* real totals
    than single-day draws (docs/EVALUATION.md), so it is kept only for that comparison.
    """
    y = np.asarray(y, dtype=float)
    n = len(y)
    out = np.zeros((n_paths, len(future_weekdays)))
    if n == 0:
        return out
    start = max(0, n - POOL_DAYS)
    pool = y[start:]
    pool_wd = (first_weekday + np.arange(start, n)) % 7
    if block and len(pool) >= block:
        return _block_draws(pool, len(future_weekdays), rng, n_paths, block)
    by_dow, keys = strata(pool_wd, tier)
    for j, wd in enumerate(future_weekdays):
        key = wd if by_dow else int(wd >= 5)
        candidates = pool[keys == key]
        if len(candidates) == 0:  # e.g. a 14-day pool that has no weekend yet
            candidates = pool
        out[:, j] = rng.choice(candidates, size=n_paths)
    return out


def _block_draws(
    pool: np.ndarray, h: int, rng: np.random.Generator, n_paths: int, block: int
) -> np.ndarray:
    out = np.empty((n_paths, h))
    for j0 in range(0, h, block):
        length = min(block, h - j0)
        s = rng.integers(0, len(pool) - block + 1, size=n_paths)
        out[:, j0 : j0 + length] = pool[s[:, None] + np.arange(length)[None, :]]
    return out


def recentre(paths: np.ndarray, target_total: float) -> np.ndarray:
    """Scale every path so the mean path total equals `target_total` (skipped if it is 0)."""
    mean_total = paths.sum(axis=1).mean() if paths.size else 0.0
    if mean_total <= 0:
        return paths
    return paths * (target_total / mean_total)


@dataclass(frozen=True)
class CycleSimulation:
    """Cumulative cycle spend per path and day: `totals[p, d]` = spent by the end of `days[d]`."""

    days: list[date]
    totals: np.ndarray

    @property
    def final(self) -> np.ndarray:
        return self.totals[:, -1]


def simulate_cycle(
    *,
    y: np.ndarray,
    first_weekday: int,
    tier: int,
    today: date,
    days_left: int,
    model_forecast: np.ndarray,
    variable_today: int,
    spent_so_far: int,
    bills: Sequence[tuple[date, int]],
    extra: Sequence[tuple[date, int]] = (),
    seed: int,
    n_paths: int = N_PATHS,
) -> CycleSimulation:
    """Simulate the rest of the cycle, today included.

    `model_forecast[0]` is the model's *full* forecast for today; what was already spent today on
    variable spending is subtracted from each path's today (never below 0), the same way the
    point forecast does it. `bills` and `extra` (e.g. a planned purchase) land on their dates;
    overdue bills land today.
    """
    days = [today + timedelta(days=i) for i in range(days_left)]
    rng = np.random.default_rng(seed)
    draws = bootstrap_days(y, first_weekday, [d.weekday() for d in days], tier, rng, n_paths)
    draws[:, 0] = np.maximum(0.0, draws[:, 0] - variable_today)
    target = max(0.0, float(model_forecast[0]) - variable_today) + float(model_forecast[1:].sum())
    paths = recentre(draws, target)

    fixed = np.zeros(days_left)
    for due, amount in [*bills, *extra]:
        fixed[min(max(0, (due - today).days), days_left - 1)] += amount
    totals = spent_so_far + np.cumsum(paths + fixed, axis=1)
    return CycleSimulation(days, totals)


@dataclass(frozen=True)
class RangeSummary:
    p10_total: int
    p50_total: int
    p90_total: int
    fan: list[tuple[date, int, int, int]]  # (day, P10, P50, P90) of the cumulative total
    overrun_probability: float | None  # share of paths ending above the budget
    # First day spending passes the budget: P10 = early (bad case), P90 = late. None = the budget
    # is not passed by the end of the cycle at that quantile.
    runway: tuple[date | None, date | None, date | None] | None


def summarise(sim: CycleSimulation, budget: int | None) -> RangeSummary:
    q = np.quantile(sim.totals, [LOW, MID, HIGH], axis=0)
    fan = [(d, round(q[0, i]), round(q[1, i]), round(q[2, i])) for i, d in enumerate(sim.days)]
    overrun = None
    runway = None
    if budget is not None:
        over = sim.totals > budget
        overrun = round(float(over[:, -1].mean()), 4)
        # Index of the first day over budget per path; "never" sorts after every real day.
        first = np.where(over.any(axis=1), over.argmax(axis=1), len(sim.days))
        picks = np.quantile(first, [LOW, MID, HIGH], method="inverted_cdf")
        runway = tuple(sim.days[int(i)] if i < len(sim.days) else None for i in picks)
    return RangeSummary(
        p10_total=fan[-1][1],
        p50_total=fan[-1][2],
        p90_total=fan[-1][3],
        fan=fan,
        overrun_probability=overrun,
        runway=runway,  # type: ignore[arg-type]
    )


def interval_hit(
    y_train: np.ndarray,
    first_weekday: int,
    weekdays_ahead: Sequence[int],
    tier: int,
    forecast_totals: dict[str, float],
    actual_total: float,
    seed: int,
    n_paths: int = N_PATHS,
) -> dict[str, bool]:
    """Backtest helper: was the actual H-day total inside each model's P10–P90 range?

    The bootstrap is drawn once; recentring it on each model's own forecast gives that model's
    range (the same construction the app uses).
    """
    rng = np.random.default_rng(seed)
    totals = bootstrap_days(y_train, first_weekday, weekdays_ahead, tier, rng, n_paths).sum(axis=1)
    mean = totals.mean()
    out = {}
    for name, f_total in forecast_totals.items():
        scaled = totals * (f_total / mean) if mean > 0 else totals
        lo, hi = np.quantile(scaled, [LOW, HIGH])
        out[name] = bool(lo - 1e-6 <= actual_total <= hi + 1e-6)
    return out
