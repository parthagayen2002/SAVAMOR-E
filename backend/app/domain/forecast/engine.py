"""Glue between the series, the backtest and what the API is allowed to say (§4.2, §4.5).

The API, not the app, decides every label and badge: a forecast response carries its tier,
label, model and `allowed_badges`, so the phone can never call a 10-day run-rate "ML".
"""

from dataclasses import asdict, dataclass
from typing import Any

import numpy as np

from app.domain.forecast.backtest import (
    BACKTEST_VERSION,
    PARSIMONY_MARGIN,
    BacktestResult,
    SelectionReason,
)
from app.domain.forecast.models import BASELINE, MODELS, ModelFailure
from app.domain.forecast.series import DailySeries, unlock_in_days


@dataclass(frozen=True)
class ScoreSummary:
    name: str
    cum_mae: float | None
    daily_mae: float | None
    bias: float | None
    failures: int
    coverage: float | None = None  # P10–P90 coverage in the backtest (added in 3B)


@dataclass(frozen=True)
class BacktestSummary:
    """The persisted part of a backtest (what the leaderboard shows)."""

    version: str
    tier: int
    horizon_days: int
    min_train_days: int
    step_days: int
    n_origins: int
    selected: str
    reason: SelectionReason
    scores: tuple[ScoreSummary, ...]
    computed_at: str  # ISO timestamp from the injected clock

    @property
    def reliable(self) -> bool:
        return self.reason != "not_enough_origins"

    @classmethod
    def from_result(cls, r: BacktestResult, computed_at: str) -> "BacktestSummary":
        return cls(
            version=BACKTEST_VERSION,
            tier=r.tier,
            horizon_days=r.config.horizon,
            min_train_days=r.config.min_train,
            step_days=r.config.step,
            n_origins=len(r.origins),
            selected=r.selected,
            reason=r.reason,
            scores=tuple(
                ScoreSummary(s.name, s.cum_mae, s.daily_mae, s.bias, s.failures, s.coverage)
                for s in r.scores
            ),
            computed_at=computed_at,
        )

    def to_json(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> "BacktestSummary":
        return cls(**{**data, "scores": tuple(ScoreSummary(**s) for s in data["scores"])})


def predict(series: DailySeries, model: str, h: int) -> np.ndarray:
    """Daily variable-spend forecast for the `h` days after the series (index 0 = today)."""
    if h <= 0:
        return np.zeros(0)
    if series.history_days == 0:
        return np.zeros(h)
    try:
        return MODELS[model].forecast(series.values, h, series.first_weekday)
    except ModelFailure:
        return MODELS[BASELINE].forecast(series.values, h, series.first_weekday)


def label_for(tier: int, history_days: int, summary: BacktestSummary | None) -> str:
    if tier == 0:
        if history_days == 0:
            return "No spending history yet"
        return f"Rough estimate · based on {history_days} {'day' if history_days == 1 else 'days'}"
    assert summary is not None
    if tier == 1 or not summary.reliable:
        return f"Forecast · {MODELS[summary.selected].display_name}"
    ranked = sum(1 for s in summary.scores if s.cum_mae is not None)
    return f"Forecast · best of {ranked} models"


def allowed_badges(
    tier: int, summary: BacktestSummary | None, has_budget: bool = False
) -> list[str]:
    """What the app may show next to the number. A range (and, with a budget, an overrun
    probability) only from tier 1: a run-rate on under two weeks has no honest spread."""
    if tier == 0:
        return ["rough_estimate"]
    badges = ["forecast"]
    if summary is not None and summary.reliable:
        badges.append("backtested")
    badges.append("range")
    if has_budget:
        badges.append("overrun_probability")
    badges.append("leaderboard")
    return badges


def note_for(tier: int, history_days: int, summary: BacktestSummary | None) -> str | None:
    if tier == 0:
        days = unlock_in_days(history_days)
        return (
            f"Based on your average so far. Forecast unlocks in {days} "
            f"{'day' if days == 1 else 'days'}."
        )
    assert summary is not None
    if summary.reason == "not_enough_origins":
        return "Not enough history to compare models reliably yet, so the simple average is used."
    if summary.reason == "baseline_within_margin":
        return (
            "The simple average is as accurate as the more complex models for your data "
            f"(within {round(PARSIMONY_MARGIN * 100)}%), so it is used."
        )
    if summary.selected == BASELINE:
        return "The simple average was the most accurate model on your history."
    return None
