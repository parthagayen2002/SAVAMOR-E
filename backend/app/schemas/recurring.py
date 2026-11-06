import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.domain.enums import RECURRING_FREQUENCIES, Frequency
from app.schemas.common import Name, OptionalText, OutModel, Paise

BillType = Literal["bill", "emi", "insurance"]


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
    bill_type: BillType = Field(
        default="bill", description="emi: a loan instalment; insurance: a policy premium"
    )
    provider: OptionalText(100) = Field(default=None, description="Lender or insurer")
    cover_paise: Paise | None = Field(default=None, description="Insurance only: sum insured")
    loan_amount_paise: Paise | None = Field(default=None, description="EMI only: amount borrowed")
    emi_total: int | None = Field(
        default=None, ge=1, le=600, description="EMI only: instalments in the whole loan"
    )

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
        if self.bill_type == "emi":
            if self.frequency != Frequency.MONTHLY:
                raise ValueError("EMIs are monthly")
            if self.end_date is None:
                raise ValueError("an EMI needs end_date: the date of the last EMI")
        if self.bill_type == "insurance" and self.frequency == Frequency.WEEKLY:
            raise ValueError("insurance premiums are monthly or yearly")
        if self.cover_paise is not None and self.bill_type != "insurance":
            raise ValueError("cover_paise is only for insurance")
        if (self.loan_amount_paise is not None or self.emi_total is not None) and (
            self.bill_type != "emi"
        ):
            raise ValueError("loan_amount_paise and emi_total are only for EMIs")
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
    bill_type: BillType | None = None
    provider: OptionalText(100) = None
    cover_paise: Paise | None = None
    loan_amount_paise: Paise | None = None
    emi_total: int | None = Field(default=None, ge=1, le=600)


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
    bill_type: BillType = "bill"
    provider: str | None = None
    cover_paise: int | None = None
    loan_amount_paise: int | None = None
    emi_total: int | None = None

    model_config = {"from_attributes": True}


OccurrenceStatus = Literal["paid", "unpaid", "overdue"]


class OccurrenceOut(OutModel):
    recurring_expense_id: uuid.UUID
    name: str
    category_id: uuid.UUID
    amount_paise: int
    due_date: date
    status: OccurrenceStatus
    bill_type: BillType = "bill"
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
