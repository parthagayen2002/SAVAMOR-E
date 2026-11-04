import uuid
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, model_validator

from app.domain.enums import ExpenseKind, ExpenseSource
from app.schemas.common import OptionalText, OutModel, Paise

TagName = Annotated[
    str, StringConstraints(strip_whitespace=True, to_lower=True, min_length=1, max_length=30)
]
MAX_TAGS = 10


class _WhenMixin(BaseModel):
    spent_at: datetime | None = Field(
        default=None,
        description="Exact time. If it has no UTC offset, it is read in the user's timezone.",
    )
    spent_on: date | None = Field(
        default=None, description="Date-only entry (time unknown; excluded from the heatmap)."
    )

    @model_validator(mode="after")
    def _one_of_when(self):
        if self.spent_at is not None and self.spent_on is not None:
            raise ValueError("Send either spent_at or spent_on, not both")
        return self


class ExpenseCreate(_WhenMixin):
    amount_paise: Paise
    category_id: uuid.UUID
    merchant: OptionalText(100) = None
    note: OptionalText(500) = None
    tags: list[TagName] = Field(default_factory=list, max_length=MAX_TAGS)
    kind: ExpenseKind = ExpenseKind.VARIABLE


class ExpensePatch(_WhenMixin):
    """Partial update: only fields present in the request body are changed."""

    amount_paise: Paise | None = None
    category_id: uuid.UUID | None = None
    merchant: OptionalText(100) = None
    note: OptionalText(500) = None
    tags: list[TagName] | None = Field(default=None, max_length=MAX_TAGS)
    kind: ExpenseKind | None = None


class ExpenseBulkCreate(BaseModel):
    """All-or-nothing creation of confirmed drafts (natural-language entry, Phase 5)."""

    items: list[ExpenseCreate] = Field(min_length=1, max_length=50)
    source: Literal[ExpenseSource.MANUAL, ExpenseSource.NL] = ExpenseSource.MANUAL


class ExpenseOut(OutModel):
    id: uuid.UUID
    amount_paise: int
    spent_at: datetime
    local_date: date
    time_known: bool
    category_id: uuid.UUID
    category_name: str
    merchant: str | None
    note: str | None
    tags: list[str]
    kind: ExpenseKind
    source: ExpenseSource
    recurring_expense_id: uuid.UUID | None
    occurrence_date: date | None
    is_synthetic: bool
    created_at: datetime
    updated_at: datetime


class ExpensePage(OutModel):
    items: list[ExpenseOut]
    next_cursor: str | None


class NameCount(OutModel):
    name: str
    count: int
