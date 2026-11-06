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
    disclaimer: str = DISCLAIMER
