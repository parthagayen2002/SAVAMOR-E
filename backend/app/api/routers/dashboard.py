import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import DB, CurrentUser, Now
from app.domain.enums import ExpenseKind
from app.schemas.dashboard import (
    CategoryTotalsOut,
    CompareOut,
    Granularity,
    HomeSummary,
    TotalsOut,
)
from app.schemas.heatmap import CalendarOut, HourHeatmapOut
from app.services import analytics, dashboard, heatmap

router = APIRouter()


@router.get("/dashboard", response_model=HomeSummary, tags=["dashboard"])
def home(user: CurrentUser, db: DB, now: Now):
    """Everything the Home screen needs in one call."""
    return dashboard.home(db, user, now)


@router.get("/analytics/totals", response_model=TotalsOut, tags=["analytics"])
def totals(
    user: CurrentUser,
    db: DB,
    now: Now,
    granularity: Granularity = "day",
    date_from: Annotated[date | None, Query(alias="from")] = None,
    date_to: Annotated[date | None, Query(alias="to")] = None,
    kind: ExpenseKind | None = None,
    category_id: Annotated[list[uuid.UUID] | None, Query()] = None,
):
    """Zero-filled totals per day, ISO week, calendar month or budget cycle.
    Defaults: last 30 days / 12 weeks / 6 months / 6 cycles."""
    return analytics.totals(db, user, now, granularity, date_from, date_to, kind, category_id)


@router.get("/analytics/categories", response_model=CategoryTotalsOut, tags=["analytics"])
def categories(
    user: CurrentUser,
    db: DB,
    now: Now,
    cycle_offset: Annotated[int, Query(ge=-24, le=0, description="0 = current, -1 = previous")] = 0,
):
    return analytics.category_totals(db, user, now, cycle_offset)


@router.get("/analytics/compare", response_model=CompareOut, tags=["analytics"])
def compare(user: CurrentUser, db: DB, now: Now):
    """This cycle so far vs the previous cycle up to the same day of the cycle."""
    return analytics.compare(db, user, now)


@router.get("/analytics/heatmap", response_model=HourHeatmapOut, tags=["analytics"])
def hour_heatmap(
    user: CurrentUser,
    db: DB,
    now: Now,
    weeks: Annotated[int, Query(description="Window ending today")] = 8,
    category_id: uuid.UUID | None = None,
):
    """When you spend: weekday × hour totals of day-to-day spending (bills and expenses saved
    without a time are left out), with the busiest slot and part of the day."""
    return heatmap.hours(db, user, now, weeks, category_id)


@router.get("/analytics/calendar", response_model=CalendarOut, tags=["analytics"])
def calendar(
    user: CurrentUser,
    db: DB,
    now: Now,
    cycle_offset: Annotated[int, Query(description="0 = current, -1 = previous")] = 0,
):
    """Each day of a budget cycle with its day-to-day spending, no-spend days and the biggest
    day."""
    return heatmap.calendar(db, user, now, cycle_offset)
