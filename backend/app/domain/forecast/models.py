"""Candidate forecasting models for the daily variable-spend series (docs/FORECASTING.md §4.3).

Every model has the same shape: given the training history `y` (one value per local day, oldest
first, paise as floats) and the weekday of `y[0]` (Monday = 0), return `h` non-negative daily
forecasts for the days right after the history. Models see only `y`, never anything later, which
is what makes the rolling backtest honest.
"""

import itertools
import warnings
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

Forecaster = Callable[[np.ndarray, int, int], np.ndarray]


class ModelFailure(Exception):
    """The model could not be fitted on this history (too short, degenerate, no convergence)."""


@dataclass(frozen=True)
class ModelSpec:
    name: str
    display_name: str
    tier: int  # lowest data tier where the model competes
    min_train: int  # fewest history days it can be fitted on
    complexity: int  # for tie-breaks and display: 0 = baseline, higher = more parameters
    description: str
    fn: Forecaster

    def forecast(self, y: np.ndarray, h: int, first_weekday: int) -> np.ndarray:
        if len(y) < self.min_train:
            raise ModelFailure(f"{self.name} needs at least {self.min_train} days")
        out = np.asarray(self.fn(np.asarray(y, dtype=float), h, first_weekday), dtype=float)
        if out.shape != (h,) or not np.all(np.isfinite(out)):
            raise ModelFailure(f"{self.name} produced an invalid forecast")
        return np.clip(out, 0.0, None)


# ---------- simple baselines ----------


def _window_mean(k: int) -> Forecaster:
    def fn(y: np.ndarray, h: int, _wd: int) -> np.ndarray:
        return np.full(h, y[-k:].mean())

    return fn


def seasonal_naive_7(y: np.ndarray, h: int, _wd: int) -> np.ndarray:
    """Next Monday = last Monday, and so on."""
    last_week = y[-7:]
    return np.array([last_week[i % 7] for i in range(h)])


def dow_mean(y: np.ndarray, h: int, first_weekday: int) -> np.ndarray:
    """Mean of each weekday over the last 4 weeks (falls back to the overall recent mean)."""
    n = len(y)
    window = y[-28:]
    offset = n - len(window)
    weekdays = (first_weekday + offset + np.arange(len(window))) % 7
    overall = window.mean()
    means = {
        d: window[weekdays == d].mean() if np.any(weekdays == d) else overall for d in range(7)
    }
    return np.array([means[(first_weekday + n + i) % 7] for i in range(h)])


# ---------- exponential smoothing family ----------


def _quiet(fit: Callable[[], object]) -> object:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            return fit()
        except (ValueError, np.linalg.LinAlgError) as exc:  # pragma: no cover - defensive
            raise ModelFailure(str(exc)) from exc


def ses(y: np.ndarray, h: int, _wd: int) -> np.ndarray:
    """Simple exponential smoothing, smoothing level estimated by maximum likelihood."""
    from statsmodels.tsa.holtwinters import SimpleExpSmoothing

    model = _quiet(lambda: SimpleExpSmoothing(y, initialization_method="estimated").fit())
    return np.asarray(model.forecast(h))


def croston(y: np.ndarray, h: int, _wd: int, alpha: float = 0.1) -> np.ndarray:
    """Croston's method with the Syntetos–Boylan bias correction (SBA).

    Smooths the size of non-zero days and the gap between them separately, then forecasts
    size / gap per day. Built for "intermittent" series where many days are zero.
    """
    nonzero = np.flatnonzero(y > 0)
    if len(nonzero) == 0:
        return np.zeros(h)
    size = y[nonzero[0]]
    gap = float(nonzero[0] + 1)
    since = 1
    for value in y[nonzero[0] + 1 :]:
        if value > 0:
            size += alpha * (value - size)
            gap += alpha * (since - gap)
            since = 1
        else:
            since += 1
    return np.full(h, (1 - alpha / 2) * size / gap)


def holt_winters_7(y: np.ndarray, h: int, _wd: int) -> np.ndarray:
    """Holt-Winters with an additive weekly pattern and no trend."""
    from statsmodels.tsa.holtwinters import ExponentialSmoothing

    model = _quiet(
        lambda: ExponentialSmoothing(
            y, trend=None, seasonal="add", seasonal_periods=7, initialization_method="estimated"
        ).fit()
    )
    return np.asarray(model.forecast(h))


# ---------- SARIMA ----------

SARIMA_GRID = list(itertools.product((0, 1), repeat=4))  # (p, q, P, Q)


def sarima_fit_best(y: np.ndarray) -> tuple[tuple[int, int, int, int], object]:
    """Fit SARIMA (p,0,q)(P,0,Q,7) with a constant over the {0,1}⁴ grid; keep the lowest AIC."""
    from statsmodels.tsa.statespace.sarimax import SARIMAX

    best: tuple[float, tuple[int, int, int, int], object] | None = None
    for order in SARIMA_GRID:
        p, q, sp, sq = order
        try:
            res = _quiet(
                lambda p=p, q=q, sp=sp, sq=sq: SARIMAX(
                    y, order=(p, 0, q), seasonal_order=(sp, 0, sq, 7), trend="c"
                ).fit(disp=False, maxiter=50)
            )
        except ModelFailure:  # pragma: no cover - defensive
            continue
        aic = float(res.aic)
        if np.isfinite(aic) and (best is None or aic < best[0]):
            best = (aic, order, res)
    if best is None:  # pragma: no cover - defensive
        raise ModelFailure("no SARIMA order could be fitted")
    return best[1], best[2]


def sarima(y: np.ndarray, h: int, _wd: int) -> np.ndarray:
    _order, res = sarima_fit_best(y)
    return np.asarray(res.forecast(h))


# ---------- registry ----------

BASELINE = "naive_mean_28"

MODELS: dict[str, ModelSpec] = {
    m.name: m
    for m in [
        ModelSpec(
            BASELINE,
            "Simple average (28 days)",
            0,
            1,
            0,
            "Average daily spend over the last 28 days (or all days if fewer).",
            _window_mean(28),
        ),
        ModelSpec(
            "seasonal_naive_7",
            "Same as last week",
            1,
            7,
            0,
            "Each day repeats the same weekday last week.",
            seasonal_naive_7,
        ),
        ModelSpec(
            "dow_mean",
            "Weekday average",
            1,
            7,
            1,
            "Average for each weekday over the last 4 weeks, so weekends can differ.",
            dow_mean,
        ),
        ModelSpec(
            "ma_7",
            "7-day average",
            1,
            7,
            0,
            "Average daily spend over the last 7 days.",
            _window_mean(7),
        ),
        ModelSpec(
            "ma_14",
            "14-day average",
            1,
            7,
            0,
            "Average daily spend over the last 14 days.",
            _window_mean(14),
        ),
        ModelSpec(
            "ses",
            "Exponential smoothing",
            1,
            7,
            1,
            "A weighted average where recent days count more; the weighting is learnt from data.",
            ses,
        ),
        ModelSpec(
            "croston",
            "Croston (intermittent)",
            1,
            7,
            2,
            "Forecasts how big spending days are and how often they happen, separately.",
            croston,
        ),
        ModelSpec(
            "holt_winters_7",
            "Holt-Winters (weekly)",
            2,
            28,
            3,
            "Exponential smoothing plus a learnt weekly pattern.",
            holt_winters_7,
        ),
        ModelSpec(
            "sarima",
            "SARIMA (weekly)",
            2,
            28,
            4,
            "A statistical time-series model with a weekly cycle; order chosen by AIC.",
            sarima,
        ),
    ]
}


def candidates_for(tier: int) -> list[ModelSpec]:
    return [m for m in MODELS.values() if m.tier <= tier]
