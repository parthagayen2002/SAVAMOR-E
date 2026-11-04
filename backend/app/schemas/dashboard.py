import uuid
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.common import Warning
from app.schemas.expense import ExpenseOut
from app.schemas.recurring import OccurrenceOut


class CycleInfo(BaseModel):
    start: date
    end: date
    today: date
    days_total: int
    days_left: int = Field(description="Including today")
    days_elapsed: int = Field(description="Complete days before today")


class SafeToSpendOut(BaseModel):
    daily_allowance_paise: int = Field(description="Big number on Home; fixed for the day")
    left_today_paise: int = Field(description="Allowance minus today's spending; can go negative")
    is_deficit: bool
    deficit_paise: int
    budget_paise: int
    spent_before_today_paise: int
    bills_reserved_paise: int
    days_left: int


class RunwayOut(BaseModel):
    label: str = "Rough estimate · at your current pace"
    method: Literal["run_rate"] = "run_rate"
    average_daily_variable_paise: int
    projected_total_paise: int
    runs_out_on: date | None
    spare_paise: int
    over_by_paise: int


class BillsOut(BaseModel):
    overdue: list[OccurrenceOut]
    upcoming: list[OccurrenceOut] = Field(description="Unpaid, due today or later this cycle")
    unpaid_total_paise: int


class CategorySpend(BaseModel):
    category_id: uuid.UUID
    name: str
    icon: str | None
    color: str | None
    spent_paise: int
    count: int
    limit_paise: int | None
    percent_of_limit: float | None
    share_of_spent: float = Field(description="Fraction of total spend in the period, 0..1")
    over_limit: bool


class GoalProgress(BaseModel):
    id: uuid.UUID
    name: str
    target_paise: int
    saved_paise: int
    monthly_contribution_paise: int
    progress: float = Field(description="saved / target, 0..1")
    target_date: date | None
    is_synthetic: bool


class SavingsOut(BaseModel):
    goals: list[GoalProgress]
    monthly_contributions_paise: int


class HomeSummary(BaseModel):
    cycle: CycleInfo
    budget_paise: int | None
    spent_paise: int
    remaining_paise: int | None
    spent_today_paise: int
    safe_to_spend: SafeToSpendOut | None = Field(description="null until a budget is set")
    average_daily_spend_paise: int | None = Field(
        description="Average daily variable spending over complete days of this cycle"
    )
    runway: RunwayOut | None
    bills: BillsOut
    recent_transactions: list[ExpenseOut]
    category_breakdown: list[CategorySpend]
    savings: SavingsOut
    income_expected_paise: int | None
    has_synthetic_data: bool
    warnings: list[Warning]


# ---------- analytics ----------

Granularity = Literal["day", "week", "month", "cycle"]


class Bucket(BaseModel):
    start: date
    end: date
    total_paise: int
    count: int
    is_partial: bool = Field(description="Bucket extends past today or the requested range")


class TotalsOut(BaseModel):
    granularity: Granularity
    date_from: date
    date_to: date
    buckets: list[Bucket]
    total_paise: int
    average_per_bucket_paise: int


class CategoryTotalsOut(BaseModel):
    cycle_start: date
    cycle_end: date
    budget_paise: int | None
    total_paise: int
    categories: list[CategorySpend]


class ComparePoint(BaseModel):
    day: int = Field(description="Day of cycle, 1-based")
    current_paise: int | None = Field(description="Cumulative; null for days after today")
    previous_paise: int | None = Field(description="Cumulative; null past the previous cycle's end")


class CategoryDelta(BaseModel):
    category_id: uuid.UUID
    name: str
    current_paise: int
    previous_paise: int
    change_paise: int


class CompareOut(BaseModel):
    day_of_cycle: int
    current_start: date
    current_through: date
    previous_start: date
    previous_through: date
    current_paise: int
    previous_paise: int
    change_paise: int
    change_ratio: float | None = Field(description="(current − previous) / previous; null if 0")
    previous_full_cycle_paise: int
    by_kind: dict[str, dict[str, int]]
    by_category: list[CategoryDelta]
    cumulative: list[ComparePoint]
