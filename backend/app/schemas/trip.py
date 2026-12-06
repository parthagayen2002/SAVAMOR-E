"""Trip plan: request and response bodies."""

import datetime as dt
import uuid
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

from app.schemas.common import OptionalText, OutModel, Paise

TripName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
KindName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=30)]
# One emoji, which can be several code points (a family emoji is 5).
KindEmoji = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=8)]
BuiltInKey = Literal[
    "train", "bus", "flight", "cab", "hotel", "food", "tickets", "shopping", "other"
]


class TripCreate(BaseModel):
    name: TripName
    destination: OptionalText(60) = None
    start_date: date
    end_date: date
    budget_paise: Paise
    note: OptionalText(500) = None


class TripPatch(BaseModel):
    name: TripName | None = None
    destination: OptionalText(60) = None
    start_date: date | None = None
    end_date: date | None = None
    budget_paise: Paise | None = None
    note: OptionalText(500) = None


class TripOut(OutModel):
    id: uuid.UUID
    name: str
    destination: str | None
    start_date: date
    end_date: date
    budget_paise: int
    note: str | None
    days: int = Field(description="Days in the trip, counting both ends")
    spent_paise: int
    left_paise: int = Field(description="Budget minus spent; negative when over budget")
    expense_count: int


class KindTotal(OutModel):
    kind_id: str = Field(description="A built-in kind's key, or a custom kind's id")
    name: str
    emoji: str
    total_paise: int


class TripExpenseOut(OutModel):
    id: uuid.UUID
    amount_paise: int
    day: date
    kind: str = Field(description="A built-in kind's key; 'other' when a custom kind is set")
    custom_kind_id: uuid.UUID | None
    kind_name: str
    kind_emoji: str
    note: str | None
    created_at: datetime


class TripSection(OutModel):
    key: Literal["before", "day", "after"]
    day_number: int | None
    date: dt.date | None = Field(description="Only for a day of the trip")
    label: str
    total_paise: int
    expenses: list[TripExpenseOut] = Field(description="Newest added first")


class TripDetailOut(TripOut):
    by_kind: list[KindTotal] = Field(description="Largest first")
    sections: list[TripSection] = Field(
        description="Before the trip, then each day that has expenses, then After the trip"
    )


class TripExpenseCreate(BaseModel):
    amount_paise: Paise
    day: date | None = Field(
        default=None, description="The day it was paid. Default today; not in the future."
    )
    kind: BuiltInKey = "other"
    custom_kind_id: uuid.UUID | None = Field(
        default=None, description="One of the user's own kinds; wins over `kind`"
    )
    note: OptionalText(100) = None


class TripExpensePatch(BaseModel):
    amount_paise: Paise | None = None
    day: date | None = None
    kind: BuiltInKey | None = None
    custom_kind_id: uuid.UUID | None = None
    note: OptionalText(100) = None


class TripKindCreate(BaseModel):
    name: KindName
    emoji: KindEmoji


class TripKindOut(OutModel):
    id: str = Field(description="A built-in kind's key, or a custom kind's id")
    name: str
    emoji: str
    custom: bool
