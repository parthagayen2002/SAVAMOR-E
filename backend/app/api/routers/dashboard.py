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
from app.services import analytics, dashboard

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
