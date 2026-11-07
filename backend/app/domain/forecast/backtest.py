"""Rolling-origin backtest and model selection (docs/FORECASTING.md §4.4–4.5).

At each origin `o` every model is fitted on days `[0, o)` only and asked for the next `H` days,
which are then compared with what really happened. Origins move forward in time; the training
window only grows (an "expanding window"). All models are scored on exactly the same origins.

The primary metric is the mean absolute error of the H-day *total* (₹), because the app uses
totals ("will I stay within budget?"), not single days. Daily MAE and bias are reported too.
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Literal

import numpy as np

from app.domain.forecast.models import (
    BASELINE,
    ModelFailure,
    ModelSpec,
    candidates_for,
    sarima_fit_best,
)
from app.domain.forecast.montecarlo import interval_hit

# Bump when models, configs or selection rules change, so cached runs are recomputed.
BACKTEST_VERSION = "3b.2"

PARSIMONY_MARGIN = 0.05  # the baseline wins if within 5% of the best model
MIN_RELIABLE_ORIGINS = 5
SARIMA_RESELECT_EVERY = 7  # origins between SARIMA order searches in the backtest


@dataclass(frozen=True)
class BacktestConfig:
    min_train: int
    horizon: int
    step: int
    max_origins: int


TIER_CONFIG: dict[int, BacktestConfig] = {
    1: BacktestConfig(min_train=7, horizon=7, step=1, max_origins=30),
    2: BacktestConfig(min_train=28, horizon=14, step=2, max_origins=30),
}

SelectionReason = Literal["lowest_error", "baseline_within_margin", "not_enough_origins"]


@dataclass
class ModelScore:
    name: str
    cum_mae: float | None  # paise; None if the model failed at any origin
    daily_mae: float | None
    bias: float | None  # mean (forecast − actual) of the H-day total; > 0 = over-forecasts
    failures: int = 0
    coverage: float | None = None  # share of origins where the actual total fell in P10–P90

    @property
    def ok(self) -> bool:
        return self.cum_mae is not None


@dataclass
class BacktestResult:
    tier: int
    config: BacktestConfig
    origins: list[int]
    scores: list[ModelScore]  # ranked: best first, failed models last
    selected: str
    reason: SelectionReason
    # origin → model → H-day forecast. Kept for tests and the coverage check; not persisted.
    forecasts: dict[int, dict[str, np.ndarray]] = field(default_factory=dict, repr=False)

    @property
    def reliable(self) -> bool:
        return self.reason != "not_enough_origins"

    def score(self, name: str) -> ModelScore:
        return next(s for s in self.scores if s.name == name)


def origins_for(n: int, cfg: BacktestConfig) -> list[int]:
    """Origins ending at the latest possible one (n − H), stepping back, oldest first."""
    last = n - cfg.horizon
    if last < cfg.min_train:
        return []
    picked = list(range(last, cfg.min_train - 1, -cfg.step))[: cfg.max_origins]
    return sorted(picked)


# A rolling model returns its forecast at each origin it managed, and how many origins failed.
RollingFn = Callable[[np.ndarray, list[int], int, int], tuple[dict[int, np.ndarray], int]]


def _sarima_rolling(
    y: np.ndarray, origins: list[int], h: int, _wd: int
) -> tuple[dict[int, np.ndarray], int]:
    """SARIMA in the backtest: search the order every few origins, refit that order in between.

    Every fit still uses only data before its own origin, so nothing leaks from the future; this
    only avoids re-running the 16-order search at every origin (≈0.3 s each). A failed fit counts
    against that origin only: it must never remove forecasts made at earlier origins, or later
    data would decide what earlier forecasts exist (it did on Linux, where one late fit failed).
    """
    from statsmodels.tsa.statespace.sarimax import SARIMAX

    from app.domain.forecast.models import _quiet

    out: dict[int, np.ndarray] = {}
    failures = 0
    order = None
    for i, o in enumerate(origins):
        train = y[:o]
        try:
            if order is None or i % SARIMA_RESELECT_EVERY == 0:
                order = None  # if this search fails, search again at the next origin
                order, res = sarima_fit_best(train)
            else:
                p, q, sp, sq = order
                res = _quiet(
                    lambda train=train, p=p, q=q, sp=sp, sq=sq: SARIMAX(
                        train, order=(p, 0, q), seasonal_order=(sp, 0, sq, 7), trend="c"
                    ).fit(disp=False, maxiter=50)
                )
            f = np.asarray(res.forecast(h), dtype=float)
            if f.shape != (h,) or not np.all(np.isfinite(f)):
                raise ModelFailure("sarima produced an invalid forecast")
        except ModelFailure:
            failures += 1
            continue
        out[o] = np.clip(f, 0.0, None)
    return out, failures


ROLLING: dict[str, RollingFn] = {"sarima": _sarima_rolling}


def _forecasts_for(
    spec: ModelSpec, y: np.ndarray, origins: list[int], h: int, first_weekday: int
) -> tuple[dict[int, np.ndarray], int]:
    """Forecasts at each origin and the number of origins where the model failed."""
    rolling = ROLLING.get(spec.name)
    if rolling is not None:
        return rolling(y, origins, h, first_weekday)
    out: dict[int, np.ndarray] = {}
    failures = 0
    for o in origins:
        try:
            out[o] = spec.forecast(y[:o], h, first_weekday)
        except ModelFailure:
            failures += 1
    return out, failures


def run_backtest(
    y: np.ndarray, first_weekday: int, tier: int, models: list[ModelSpec] | None = None
) -> BacktestResult:
    """Score every candidate for `tier` on the same rolling origins and pick one."""
    if tier not in TIER_CONFIG:
        raise ValueError("the backtest runs only for tiers 1 and 2")
    cfg = TIER_CONFIG[tier]
    y = np.asarray(y, dtype=float)
    origins = origins_for(len(y), cfg)
    specs = models if models is not None else candidates_for(tier)

    forecasts: dict[int, dict[str, np.ndarray]] = {o: {} for o in origins}
    scores: list[ModelScore] = []
    for spec in specs:
        per_origin, failures = _forecasts_for(spec, y, origins, cfg.horizon, first_weekday)
        for o, f in per_origin.items():
            forecasts[o][spec.name] = f
        if failures or not origins:
            scores.append(ModelScore(spec.name, None, None, None, failures))
            continue
        cum_err = []
        daily_err = []
        for o in origins:
            actual = y[o : o + cfg.horizon]
            f = per_origin[o]
            cum_err.append(f.sum() - actual.sum())
            daily_err.append(np.abs(f - actual).mean())
        cum = np.asarray(cum_err)
        scores.append(
            ModelScore(
                spec.name, float(np.abs(cum).mean()), float(np.mean(daily_err)), float(cum.mean())
            )
        )

    _add_coverage(scores, y, first_weekday, tier, origins, cfg.horizon, forecasts)

    complexity = {spec.name: spec.complexity for spec in specs}
    ranked = sorted(
        scores,
        key=lambda s: (
            not s.ok,
            # Errors equal to within 1/1000 paisa are ties (float noise): simpler model first.
            round(s.cum_mae, 3) if s.ok else 0.0,
            complexity[s.name],
            s.name,
        ),
    )
    selected, reason = _select(ranked, len(origins))
    return BacktestResult(tier, cfg, origins, ranked, selected, reason, forecasts)


def _add_coverage(
    scores: list[ModelScore],
    y: np.ndarray,
    first_weekday: int,
    tier: int,
    origins: list[int],
    h: int,
    forecasts: dict[int, dict[str, np.ndarray]],
) -> None:
    """P10–P90 coverage per model: at each origin, bootstrap the next H days from data before
    the origin only, recentre on the model's forecast, and check whether the real total landed
    inside. The target is about 80%. Seeded by the origin, so it is reproducible."""
    ok = [s for s in scores if s.ok]
    if not ok or not origins:
        return
    hits = {s.name: 0 for s in ok}
    for o in origins:
        weekdays = [(first_weekday + o + j) % 7 for j in range(h)]
        totals = {s.name: float(forecasts[o][s.name].sum()) for s in ok}
        actual = float(y[o : o + h].sum())
        hit = interval_hit(y[:o], first_weekday, weekdays, tier, totals, actual, seed=o)
        for name, inside in hit.items():
            hits[name] += inside
    for s in ok:
        s.coverage = hits[s.name] / len(origins)


def _select(ranked: list[ModelScore], n_origins: int) -> tuple[str, SelectionReason]:
    ok = [s for s in ranked if s.ok]
    if n_origins < MIN_RELIABLE_ORIGINS or not ok:
        return BASELINE, "not_enough_origins"
    best = ok[0]
    baseline = next((s for s in ok if s.name == BASELINE), None)
    if best.name == BASELINE:
        return BASELINE, "lowest_error"
    if baseline is not None and baseline.cum_mae <= best.cum_mae * (1 + PARSIMONY_MARGIN):
        return BASELINE, "baseline_within_margin"
    return best.name, "lowest_error"
