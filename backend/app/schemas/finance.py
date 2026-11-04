"""Income, budget plans, savings goals and the cycle summary."""

import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.domain.enums import INCOME_FREQUENCIES, Frequency
from app.schemas.common import Name, NonNegativePaise, OutModel, Paise, Warning
from app.schemas.recurring import OccurrenceOut

# ---------- income ----------


class IncomeBase(BaseModel):
    name: Name
    amount_paise: Paise
    frequency: Frequency = Frequency.MONTHLY
    pay_day: int | None = Field(default=None, ge=1, le=31)
    anchor_date: date | None = None
    is_active: bool = True

    @model_validator(mode="after")
    def _consistent(self):
        f = self.frequency
        if f not in INCOME_FREQUENCIES:
            raise ValueError("frequency must be monthly, weekly, biweekly or one_time")
        if f == Frequency.MONTHLY and self.pay_day is None:
            raise ValueError("monthly income needs pay_day (1..31)")
        if f == Frequency.WEEKLY and (self.pay_day is None or self.pay_day > 7):
            raise ValueError("weekly income needs pay_day as ISO weekday 1 (Mon) .. 7 (Sun)")
        if f in (Frequency.BIWEEKLY, Frequency.ONE_TIME):
            if self.anchor_date is None:
                raise ValueError(f"{f.value} income needs anchor_date")
            if self.pay_day is not None:
                raise ValueError(f"pay_day is not used for {f.value} income")
        return self


class IncomeCreate(IncomeBase):
    pass


class IncomePatch(BaseModel):
    name: Name | None = None
    amount_paise: Paise | None = None
    frequency: Frequency | None = None
    pay_day: int | None = Field(default=None, ge=1, le=31)
    anchor_date: date | None = None
    is_active: bool | None = None


class IncomeOut(OutModel):
    id: uuid.UUID
    name: str
    amount_paise: int
    frequency: Frequency
    pay_day: int | None
    anchor_date: date | None
    is_active: bool
    is_synthetic: bool = False
    created_at: datetime

    model_config = {"from_attributes": True}


# ---------- budget ----------


class CategoryLimit(BaseModel):
    category_id: uuid.UUID
    limit_paise: Paise

    model_config = {"from_attributes": True}


class BudgetPlanIn(BaseModel):
    budget_paise: Paise = Field(description="Monthly SPENDING budget (savings are separate)")
    category_limits: list[CategoryLimit] = Field(default_factory=list, max_length=50)
    effective_from: date | None = Field(
        default=None, description="Must be a cycle start date; defaults to the current cycle"
    )


class BudgetPlanOut(OutModel):
    id: uuid.UUID
    effective_from: date
    budget_paise: int
    category_limits: list[CategoryLimit]
    is_synthetic: bool = False
    warnings: list[Warning] = []


# ---------- savings goals ----------


class SavingsGoalBase(BaseModel):
    name: Name
    target_paise: Paise
    monthly_contribution_paise: NonNegativePaise = 0
    saved_paise: NonNegativePaise = 0
    target_date: date | None = None
    is_active: bool = True


class SavingsGoalCreate(SavingsGoalBase):
    pass


class SavingsGoalPatch(BaseModel):
    name: Name | None = None
    target_paise: Paise | None = None
    monthly_contribution_paise: NonNegativePaise | None = None
    saved_paise: NonNegativePaise | None = None
    target_date: date | None = None
    is_active: bool | None = None


class SavingsGoalOut(SavingsGoalBase):
    model_config = ConfigDict(
        from_attributes=True, json_schema_serialization_defaults_required=True
    )

    id: uuid.UUID
    is_synthetic: bool = False
    created_at: datetime


# ---------- cycle summary ----------


class SpentByKind(OutModel):
    variable: int = 0
    committed: int = 0
    one_off: int = 0


class CommittedSummary(OutModel):
    paid_paise: int
    unpaid_paise: int = Field(description="Unpaid + overdue bill occurrences in this cycle")
    items: list[OccurrenceOut]


class CycleSummary(OutModel):
    start: date
    end: date
    today: date
    days_total: int
    days_left: int = Field(description="Including today")
    budget_paise: int | None
    spent_paise: int
    spent_today_paise: int
    spent_by_kind: SpentByKind
    committed: CommittedSummary
    income_expected_paise: int | None = Field(description="None when no active income source")
    savings_contributions_paise: int
    warnings: list[Warning]
