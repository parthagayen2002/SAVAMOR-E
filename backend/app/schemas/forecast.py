from datetime import date
from typing import Literal

from pydantic import Field

from app.schemas.common import OutModel

DISCLAIMER = "Estimated from your past spending. It is not a guarantee."


class ForecastMeta(OutModel):
    tier: int = Field(description="0: <14 days of history · 1: 14–59 · 2: 60+")
    label: str = Field(description="Show exactly this; the app never builds model labels itself")
    model: str
    model_display_name: str
    allowed_badges: list[str]
    history_days: int = Field(
        description="Days in the training series (first variable spend → yesterday)"
    )
    unlock_in_days: int | None = Field(description="Days until the next tier; null at tier 2")
    as_of: date | None = Field(description="Last day the model has seen (yesterday)")
    note: str | None


class BacktestInfo(OutModel):
    horizon_days: int
    min_train_days: int
    step_days: int
    n_origins: int
    reliable: bool = Field(description="False when there were fewer than 5 origins")
    metric: str = "Average error of the total over the next horizon_days days (₹)"
    coverage_target: float = Field(
        0.8, description="Share of real totals a P10–P90 range should contain"
    )
    computed_at: str


class LeaderboardRow(OutModel):
    name: str
    display_name: str
    description: str
    rank: int | None = Field(description="1 = lowest error; null if the model failed")
    selected: bool
    is_baseline: bool
    cum_mae_paise: int | None = Field(description="Mean absolute error of the H-day total")
    daily_mae_paise: int | None = Field(description="Mean absolute daily error (information only)")
    bias_paise: int | None = Field(
        description="Mean signed error of the total; > 0 means it over-forecasts"
    )
    skill_vs_baseline: float | None = Field(
        description="1 − error / baseline error; > 0 means better than the simple average"
    )
    coverage: float | None = Field(
        description="Share of backtest origins where the real total fell inside this model's "
        "P10–P90 range (target ≈ 0.8)"
    )
    failed: bool


class LeaderboardOut(OutModel):
    meta: ForecastMeta
    status: Literal["locked", "unreliable", "ok"]
    selection_reason: Literal["lowest_error", "baseline_within_margin", "not_enough_origins"] | None
    backtest: BacktestInfo | None
    models: list[LeaderboardRow]


class ForecastDay(OutModel):
    date: date
    variable_paise: int


class FanPoint(OutModel):
    date: date
    p10_paise: int = Field(description="Cycle total by the end of this day: low case")
    p50_paise: int
    p90_paise: int = Field(description="High case")


class RunwayRange(OutModel):
    early: date | None = Field(description="P10: 1 in 10 simulations go over budget by this day")
    median: date | None = Field(description="P50; null = more than half never go over budget")
    late: date | None = Field(description="P90; null = at least 10% never go over budget")


class ForecastRange(OutModel):
    """Bootstrap Monte Carlo around the selected model (tiers 1–2 only)."""

    p10_total_paise: int
    p50_total_paise: int
    p90_total_paise: int
    overrun_probability: float | None = Field(
        description="Share of simulations ending above the budget; null without a budget"
    )
    runway: RunwayRange | None = Field(description="Null without a budget")
    fan: list[FanPoint] = Field(description="One point per remaining day, today first")
    simulations: int
    coverage: float | None = Field(
        description="How often such a range contained the real total in this user's backtest"
    )
    note: str


class ForecastOut(OutModel):
    meta: ForecastMeta
    cycle_start: date
    cycle_end: date
    today: date
    days_left: int = Field(description="Including today")
    budget_paise: int | None
    spent_paise: int = Field(description="Everything spent this cycle so far, today included")
    bills_remaining_paise: int = Field(
        description="Unpaid committed bills this cycle, overdue included"
    )
    variable_forecast_paise: int = Field(
        description="Forecast day-to-day spending for the rest of the cycle"
    )
    projected_total_paise: int
    projected_vs_budget_paise: int | None = Field(
        description="> 0: projected to go over budget by this much"
    )
    daily: list[ForecastDay] = Field(
        description="Forecast variable spend per remaining day; today = what is left of "
        "today's forecast"
    )
    range: ForecastRange | None = Field(
        description="P10/P50/P90, overrun probability and runway; null at tier 0 (allowed "
        "only when meta.allowed_badges contains 'range')"
    )
    disclaimer: str = DISCLAIMER
