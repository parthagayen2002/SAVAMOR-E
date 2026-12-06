import uuid
from datetime import date

from pydantic import Field

from app.schemas.common import OutModel

DAY_TO_DAY_NOTE = "Day-to-day spending only: bills are left out."


class HeatCell(OutModel):
    weekday: int = Field(description="0 = Monday … 6 = Sunday")
    hour: int = Field(description="0–23, your local time")
    total_paise: int
    count: int


class PartOfDay(OutModel):
    key: str
    label: str
    hours: str = Field(description='e.g. "5 pm–9 pm"')
    total_paise: int
    share: float


class HourHeatmapOut(OutModel):
    window_start: date
    window_end: date
    weeks: int
    category_id: uuid.UUID | None
    cells: list[HeatCell] = Field(description="Only slots with spending")
    by_weekday: list[int] = Field(description="7 totals, Monday first")
    by_hour: list[int] = Field(description="24 totals")
    parts_of_day: list[PartOfDay]
    max_cell_paise: int
    peak: HeatCell | None
    counted: int = Field(description="Expenses with a time, in the window")
    untimed: int = Field(description="Expenses saved without a time: not placed on the grid")
    total_paise: int
    headline: str
    peak_sentence: str | None
    note: str = DAY_TO_DAY_NOTE


class CalendarDay(OutModel):
    date: date
    total_paise: int
    count: int
    future: bool


class CalendarOut(OutModel):
    cycle_start: date
    cycle_end: date
    today: date
    days: list[CalendarDay]
    total_paise: int
    max_day_paise: int
    no_spend_days: int = Field(description="Days so far this cycle with nothing spent")
    spend_days: int
    biggest_day: date | None
    biggest_paise: int
    daily_budget_paise: int | None = Field(
        default=None,
        description="Day-to-day budget per day of this cycle: (its budget − its bills) ÷ its "
        "days, never below 0. None when the cycle has no budget.",
    )
    note: str = DAY_TO_DAY_NOTE
