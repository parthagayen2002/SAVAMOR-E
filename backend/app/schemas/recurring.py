import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.domain.enums import RECURRING_FREQUENCIES, Frequency
from app.schemas.common import Name, OptionalText, OutModel, Paise


class RecurringBase(BaseModel):
    name: Name
    amount_paise: Paise
    category_id: uuid.UUID
    merchant: OptionalText(100) = None
    frequency: Frequency = Frequency.MONTHLY
    due_day: int = Field(ge=1, le=31, description="Day of month, or ISO weekday 1..7 if weekly")
    due_month: int | None = Field(default=None, ge=1, le=12, description="Yearly only")
    start_date: date | None = Field(default=None, description="Defaults to today")
    end_date: date | None = None
    is_active: bool = True

    @model_validator(mode="after")
    def _consistent(self):
        if self.frequency not in RECURRING_FREQUENCIES:
            raise ValueError("frequency must be monthly, weekly or yearly")
        if self.frequency == Frequency.WEEKLY and self.due_day > 7:
            raise ValueError("weekly bills need due_day as ISO weekday 1 (Mon) .. 7 (Sun)")
        if self.frequency == Frequency.YEARLY and self.due_month is None:
            raise ValueError("yearly bills need due_month")
        if self.frequency != Frequency.YEARLY and self.due_month is not None:
            raise ValueError("due_month is only for yearly bills")
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValueError("end_date must be on or after start_date")
        return self


class RecurringCreate(RecurringBase):
    pass


class RecurringPatch(BaseModel):
    """Partial update; the merged result is re-validated as a whole."""

    name: Name | None = None
    amount_paise: Paise | None = None
    category_id: uuid.UUID | None = None
    merchant: OptionalText(100) = None
    frequency: Frequency | None = None
    due_day: int | None = Field(default=None, ge=1, le=31)
    due_month: int | None = Field(default=None, ge=1, le=12)
    start_date: date | None = None
    end_date: date | None = None
    is_active: bool | None = None


class RecurringOut(OutModel):
    id: uuid.UUID
    name: str
    amount_paise: int
    category_id: uuid.UUID
    merchant: str | None
    frequency: Frequency
    due_day: int
    due_month: int | None
    start_date: date
    end_date: date | None
    is_active: bool
    is_synthetic: bool = False
    created_at: datetime

    model_config = {"from_attributes": True}


OccurrenceStatus = Literal["paid", "unpaid", "overdue"]


class OccurrenceOut(OutModel):
    recurring_expense_id: uuid.UUID
    name: str
    category_id: uuid.UUID
    amount_paise: int
    due_date: date
    status: OccurrenceStatus
    expense_id: uuid.UUID | None = None
    paid_amount_paise: int | None = None
    paid_at: datetime | None = None


class UpcomingOut(OutModel):
    window_start: date
    window_end: date
    items: list[OccurrenceOut]
    unpaid_total_paise: int


class MarkPaidIn(BaseModel):
    occurrence_date: date
    amount_paise: Paise | None = Field(default=None, description="Defaults to the bill amount")
    spent_at: datetime | None = Field(default=None, description="Defaults to now")
