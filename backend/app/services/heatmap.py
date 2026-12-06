"""GET /analytics/heatmap (weekday × hour) and GET /analytics/calendar (days of a cycle)."""

import uuid
from collections import defaultdict
from datetime import date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain import heatmap as hm
from app.domain.cycle import cycle_for, local_date, local_range_to_utc, previous_cycle
from app.domain.enums import ExpenseKind
from app.errors import Invalid
from app.models import Expense, User
from app.schemas.heatmap import (
    CalendarDay,
    CalendarOut,
    HeatCell,
    HourHeatmapOut,
    PartOfDay,
)
from app.services import categories as category_service
from app.services import finance, recurring
from app.services.expenses import tz_of

DAY_TO_DAY = (ExpenseKind.VARIABLE, ExpenseKind.ONE_OFF)
MIN_WEEKS, MAX_WEEKS = 1, 52
MAX_CYCLES_BACK = 24


def _spends(db: Session, user: User, first: date, last: date, category_id=None):
    start, end = local_range_to_utc(first, last, tz_of(user))
    stmt = select(Expense.spent_at, Expense.amount_paise, Expense.time_known).where(
        Expense.user_id == user.id,
        Expense.deleted_at.is_(None),
        Expense.kind.in_(DAY_TO_DAY),
        Expense.spent_at >= start,
        Expense.spent_at < end,
    )
    if category_id is not None:
        stmt = stmt.where(Expense.category_id == category_id)
    return db.execute(stmt).all()


def hours(
    db: Session, user: User, now: datetime, weeks: int, category_id: uuid.UUID | None
) -> HourHeatmapOut:
    if not MIN_WEEKS <= weeks <= MAX_WEEKS:
        raise Invalid(f"weeks must be between {MIN_WEEKS} and {MAX_WEEKS}", code="bad_weeks")
    if category_id is not None:
        category_service.get_usable(db, user, category_id)
    tz = tz_of(user)
    last = local_date(now, tz)
    first = last - timedelta(days=7 * weeks - 1)
    rows = _spends(db, user, first, last, category_id)
    timed = [(r.spent_at.astimezone(tz), r.amount_paise) for r in rows if r.time_known]
    grid = hm.hour_grid(timed)
    top = hm.peak(grid)

    def cell(c: hm.Cell) -> HeatCell:
        return HeatCell(weekday=c.weekday, hour=c.hour, total_paise=c.total_paise, count=c.count)

    return HourHeatmapOut(
        window_start=first,
        window_end=last,
        weeks=weeks,
        category_id=category_id,
        cells=[cell(c) for c in grid.cells],
        by_weekday=grid.by_weekday,
        by_hour=grid.by_hour,
        parts_of_day=[
            PartOfDay(
                key=key,
                label=label,
                hours=f"{hm.hour_label(a)}–{hm.hour_label(b)}",
                total_paise=grid.by_part[key],
                share=grid.by_part[key] / grid.total_paise if grid.total_paise else 0.0,
            )
            for key, label, a, b in hm.PARTS_OF_DAY
        ],
        max_cell_paise=max((c.total_paise for c in grid.cells), default=0),
        peak=cell(top) if top else None,
        counted=grid.counted,
        untimed=sum(1 for r in rows if not r.time_known),
        total_paise=grid.total_paise,
        headline=hm.headline(grid),
        peak_sentence=hm.peak_sentence(top) if grid.counted >= hm.MIN_TIMED else None,
    )


def calendar(db: Session, user: User, now: datetime, cycle_offset: int) -> CalendarOut:
    if not -MAX_CYCLES_BACK <= cycle_offset <= 0:
        raise Invalid(f"cycle_offset must be between -{MAX_CYCLES_BACK} and 0")
    tz = tz_of(user)
    today = local_date(now, tz)
    cycle = cycle_for(today, user.cycle_start_day)
    for _ in range(-cycle_offset):
        cycle = previous_cycle(cycle, user.cycle_start_day)
    totals: dict[date, list[int]] = defaultdict(lambda: [0, 0])
    for r in _spends(db, user, cycle.start, cycle.end):
        day = totals[local_date(r.spent_at, tz)]
        day[0] += r.amount_paise
        day[1] += 1
    all_days = [cycle.start + timedelta(days=i) for i in range((cycle.end - cycle.start).days + 1)]
    summary = hm.calendar_summary(
        {d: totals[d][0] if d in totals else 0 for d in all_days},
        cycle.start,
        min(today, cycle.end),
    )
    # What each day may spend once the cycle's bills are set aside (the calendar shows
    # day-to-day spending only, so bills are taken out of the budget first).
    plan = finance.plan_for_cycle(db, user, cycle)
    daily_budget = None
    if plan is not None:
        bills = recurring.occurrences_with_status(db, user, cycle.start, cycle.end, today)
        committed = sum(
            (b.paid_amount_paise or 0) if b.status == "paid" else b.amount_paise for b in bills
        )
        daily_budget = max(0, plan.budget_paise - committed) // len(all_days)
    return CalendarOut(
        cycle_start=cycle.start,
        cycle_end=cycle.end,
        today=today,
        days=[
            CalendarDay(
                date=d,
                total_paise=totals[d][0] if d in totals else 0,
                count=totals[d][1] if d in totals else 0,
                future=d > today,
            )
            for d in all_days
        ],
        total_paise=sum(v[0] for v in totals.values()),
        max_day_paise=max((v[0] for v in totals.values()), default=0),
        no_spend_days=summary.no_spend_days,
        spend_days=summary.spend_days,
        biggest_day=summary.biggest_day,
        biggest_paise=summary.biggest_paise,
        daily_budget_paise=daily_budget,
    )
