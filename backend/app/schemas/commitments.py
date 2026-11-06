"""Phase 5E: EMIs and insurance (bills with details) and savings plans (money put in)."""

import uuid
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.schemas.common import Name, NonNegativePaise, OptionalText, OutModel, Paise

PlanKind = Literal["sip", "mutual_fund", "stocks", "lic", "fd", "rd", "ppf", "nps", "gold", "other"]
PlanFrequency = Literal["monthly", "yearly"]

TRACKING_NOTE = (
    "Amounts you put in, as you recorded them. Values are what you typed in: Savamore doesn't "
    "fetch market prices and doesn't recommend investments."
)


def _check_schedule(amount, frequency, due_day, due_month, start, end) -> None:
    regular = (amount, frequency, due_day)
    if any(v is not None for v in regular) and not all(v is not None for v in regular):
        raise ValueError("a regular contribution needs amount_paise, frequency and due_day")
    if frequency == "yearly" and due_month is None:
        raise ValueError("yearly contributions need due_month")
    if frequency != "yearly" and due_month is not None:
        raise ValueError("due_month is only for yearly contributions")
    if start and end and end < start:
        raise ValueError("end_date must be on or after start_date")


class SavingsPlanCreate(BaseModel):
    name: Name
    kind: PlanKind
    provider: OptionalText(100) = Field(default=None, description="AMC, insurer, bank or broker")
    amount_paise: Paise | None = Field(default=None, description="Regular contribution, if any")
    frequency: PlanFrequency | None = None
    due_day: int | None = Field(default=None, ge=1, le=31)
    due_month: int | None = Field(default=None, ge=1, le=12)
    start_date: date | None = Field(default=None, description="Defaults to today")
    end_date: date | None = Field(default=None, description="Maturity or last instalment")
    opening_paise: NonNegativePaise = Field(
        default=0, description="Put in before you started tracking here"
    )
    current_value_paise: NonNegativePaise | None = Field(
        default=None, description="Optional: today's value, typed in by you"
    )
    cover_paise: Paise | None = Field(default=None, description="Life cover (LIC, ULIP)")
    is_active: bool = True

    @model_validator(mode="after")
    def _consistent(self):
        _check_schedule(
            self.amount_paise,
            self.frequency,
            self.due_day,
            self.due_month,
            self.start_date,
            self.end_date,
        )
        return self


class SavingsPlanPatch(BaseModel):
    name: Name | None = None
    kind: PlanKind | None = None
    provider: OptionalText(100) = None
    amount_paise: Paise | None = None
    frequency: PlanFrequency | None = None
    due_day: int | None = Field(default=None, ge=1, le=31)
    due_month: int | None = Field(default=None, ge=1, le=12)
    start_date: date | None = None
    end_date: date | None = None
    opening_paise: NonNegativePaise | None = None
    current_value_paise: NonNegativePaise | None = None
    cover_paise: Paise | None = None
    is_active: bool | None = None


class EntryIn(BaseModel):
    amount_paise: Paise | None = Field(default=None, description="Defaults to the regular amount")
    saved_on: date | None = Field(default=None, description="Defaults to today")
    occurrence_date: date | None = Field(
        default=None, description="Ticks off this regular due date (e.g. this month's SIP)"
    )
    note: OptionalText(200) = None


class EntryOut(OutModel):
    id: uuid.UUID
    amount_paise: int
    saved_on: date
    occurrence_date: date | None
    note: str | None


class DueOut(OutModel):
    occurrence_date: date
    status: Literal["saved", "upcoming", "not_marked"]
    entry_id: uuid.UUID | None = None


class SavingsPlanOut(OutModel):
    id: uuid.UUID
    name: str
    kind: PlanKind
    provider: str | None
    amount_paise: int | None
    frequency: PlanFrequency | None
    due_day: int | None
    due_month: int | None
    start_date: date
    end_date: date | None
    opening_paise: int
    current_value_paise: int | None
    value_as_of: date | None
    cover_paise: int | None
    is_active: bool
    put_in_paise: int = Field(description="Opening amount + everything recorded here")
    this_cycle_paise: int
    this_fy_paise: int = Field(description="Recorded in this financial year (1 Apr – 31 Mar)")
    monthly_equivalent_paise: int = Field(description="Regular amount per month; 0 if none")
    value_change_paise: int | None = Field(
        description="Your typed value − money put in; null without a value"
    )
    due_this_cycle: list[DueOut]
    recent_entries: list[EntryOut] = Field(description="Newest first, at most 5")
    entries_count: int


class SavingsTotals(OutModel):
    this_cycle_paise: int
    this_fy_paise: int
    put_in_paise: int
    regular_monthly_paise: int
    value_paise: int | None = Field(description="Sum of the values you typed; null if none")
    value_known_for: int = Field(description="How many plans have a typed value")
    cover_paise: int


class SavingsOverviewOut(OutModel):
    plans: list[SavingsPlanOut]
    totals: SavingsTotals
    cycle_start: date
    cycle_end: date
    fy_label: str
    note: str = TRACKING_NOTE


class EmiOut(OutModel):
    id: uuid.UUID
    name: str
    provider: str | None
    amount_paise: int
    loan_amount_paise: int | None
    due_day: int
    total: int | None
    done: int | None
    left: int
    left_paise: int = Field(description="EMIs left × EMI: what you will still pay")
    next_due: date | None
    last_due: date | None
    is_synthetic: bool


class InsuranceOut(OutModel):
    id: uuid.UUID
    name: str
    provider: str | None
    premium_paise: int
    frequency: str
    cover_paise: int | None
    next_due: date | None
    yearly_paise: int
    monthly_paise: int = Field(description="Premium spread over a month (yearly ÷ 12)")
    end_date: date | None
    is_synthetic: bool


class CommitmentTotals(OutModel):
    emi_monthly_paise: int
    emi_left_paise: int
    debt_free_on: date | None = Field(description="Last EMI date across all loans")
    insurance_yearly_paise: int
    insurance_monthly_paise: int
    cover_paise: int


class CommitmentsOut(OutModel):
    emis: list[EmiOut]
    insurance: list[InsuranceOut]
    totals: CommitmentTotals
    note: str = (
        "EMIs and premiums are bills: Savamore keeps them aside before telling you what's safe "
        "to spend. 'Left to pay' is EMIs left × EMI, not your loan's outstanding principal."
    )
