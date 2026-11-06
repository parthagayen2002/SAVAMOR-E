import uuid
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.common import OutModel, Paise
from app.schemas.forecast import DISCLAIMER, ForecastMeta


class SimulateIn(BaseModel):
    price_paise: Paise
    category_id: uuid.UUID | None = Field(
        default=None, description="Optional: shows the effect on that category's limit"
    )
    planned_date: date | None = Field(
        default=None, description="Default today; must be within the current cycle"
    )


class BeforeAfter(OutModel):
    before: int
    after: int


class SafeToSpendImpact(OutModel):
    daily_allowance: BeforeAfter = Field(
        description="Per day for the rest of the cycle, today included, if the purchase is "
        "counted against what is left"
    )
    left_today: BeforeAfter = Field(description="Today's safe amount minus today's spending")
    days_left: int


class BudgetImpact(OutModel):
    budget_paise: int
    projected_total: BeforeAfter = Field(description="Central projection of the cycle total")
    over_budget_by: BeforeAfter = Field(description="0 when within budget")
    overspend_caused_paise: int = Field(description="How much of the overspend is the purchase")


class SavingsImpact(OutModel):
    income_paise: int
    contributions_paise: int
    taken_from_savings: BeforeAfter = Field(
        description="Savings contributions this cycle's spending would eat into"
    )


class ProbabilityImpact(OutModel):
    overrun_probability_before: float
    overrun_probability_after: float
    runway_early_before: date | None = Field(description="P10 day spending passes the budget")
    runway_early_after: date | None
    simulations: int
    same_seed: bool = Field(
        True,
        description="Before and after use the same simulated futures, so the difference "
        "is the purchase and not random noise",
    )


class CategoryLimitImpact(OutModel):
    category_id: uuid.UUID
    name: str
    limit_paise: int
    spent: BeforeAfter = Field(description="This cycle so far, then with the purchase")
    over_limit_by_after_paise: int


class FoodDays(OutModel):
    days: float = Field(description="Price ÷ average daily Food spending")
    average_daily_food_paise: int
    based_on_days: int


class EarliestFitOut(OutModel):
    status: Literal["fits_now", "fits_later", "not_within_horizon", "already_short", "no_plan"]
    date: date | None
    basis: Literal["savings", "budget"] | None = Field(
        description="savings: income − spending still covers savings goals at every cycle end; "
        "budget: the cycle's projected spending stays within its budget"
    )
    horizon_end: date
    message: str


class SimulationOut(OutModel):
    price_paise: int
    planned_date: date
    category_id: uuid.UUID | None
    today: date
    cycle_start: date
    cycle_end: date
    meta: ForecastMeta
    verdict: Literal["fits", "tight", "over_budget", "no_budget"]
    headline: str
    safe_to_spend: SafeToSpendImpact | None = Field(description="Null without a budget")
    budget: BudgetImpact | None
    savings: SavingsImpact | None = Field(description="Null without income")
    probability: ProbabilityImpact | None = Field(
        description="Null at tier 0 or without a budget (see meta.allowed_badges)"
    )
    category_limit: CategoryLimitImpact | None
    food_days: FoodDays | None = Field(description="Null when there is no recent Food spending")
    earliest_fit: EarliestFitOut
    disclaimer: str = DISCLAIMER
