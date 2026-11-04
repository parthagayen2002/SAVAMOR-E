import calendar
import uuid
from collections import defaultdict
from datetime import date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.cycle import cycle_for, local_date, local_range_to_utc, previous_cycle
from app.domain.enums import ExpenseKind
from app.errors import Invalid
from app.models import Expense, User
from app.schemas.dashboard import (
    Bucket,
    CategoryDelta,
    CategoryTotalsOut,
    CompareOut,
    ComparePoint,
    Granularity,
    TotalsOut,
)
from app.services import finance
from app.services.dashboard import category_spend
from app.services.expenses import tz_of

MAX_BUCKETS = 400
MAX_SPAN_DAYS = 3 * 366
MAX_CYCLES_BACK = 24


def _rows(
    db: Session,
    user: User,
    first: date,
    last: date,
    kind: ExpenseKind | None = None,
    category_ids: list[uuid.UUID] | None = None,
):
    start, end = local_range_to_utc(first, last, tz_of(user))
    stmt = select(Expense.spent_at, Expense.amount_paise, Expense.kind, Expense.category_id).where(
        Expense.user_id == user.id,
        Expense.deleted_at.is_(None),
        Expense.spent_at >= start,
        Expense.spent_at < end,
    )
    if kind:
        stmt = stmt.where(Expense.kind == kind)
    if category_ids:
        stmt = stmt.where(Expense.category_id.in_(category_ids))
    return db.execute(stmt).all()


def daily_totals(db: Session, user: User, first: date, last: date) -> dict[date, int]:
    tz = tz_of(user)
    out: dict[date, int] = defaultdict(int)
    for spent_at, amount, _kind, _cat in _rows(db, user, first, last):
        out[local_date(spent_at, tz)] += amount
    return out


# ---------- totals by day / week / month / cycle ----------


def _bucket_bounds(granularity: Granularity, day: date, start_day: int) -> tuple[date, date]:
    if granularity == "day":
        return day, day
    if granularity == "week":  # ISO week, Monday–Sunday
        monday = day - timedelta(days=day.weekday())
        return monday, monday + timedelta(days=6)
    if granularity == "month":
        return day.replace(day=1), day.replace(day=calendar.monthrange(day.year, day.month)[1])
    c = cycle_for(day, start_day)
    return c.start, c.end


def _default_from(granularity: Granularity, to: date, start_day: int) -> date:
    if granularity == "day":
        return to - timedelta(days=29)
    if granularity == "week":
        return to - timedelta(weeks=11)
    if granularity == "month":
        y, m = to.year, to.month - 5
        while m < 1:
            y, m = y - 1, m + 12
        return date(y, m, 1)
    c = cycle_for(to, start_day)
    for _ in range(5):
        c = previous_cycle(c, start_day)
    return c.start


def totals(
    db: Session,
    user: User,
    now: datetime,
    granularity: Granularity,
    date_from: date | None,
    date_to: date | None,
    kind: ExpenseKind | None,
    category_ids: list[uuid.UUID] | None,
) -> TotalsOut:
    """Totals per period, zero-filled. Periods are whole (a week bucket always runs
    Monday–Sunday); the bucket holding today is marked partial."""
    today = local_date(now, tz_of(user))
    to = min(date_to or today, today)
    first = date_from or _default_from(granularity, to, user.cycle_start_day)
    if first > to:
        raise Invalid("'from' must be on or before 'to'", code="bad_range")
    span_start = _bucket_bounds(granularity, first, user.cycle_start_day)[0]
    span_end = _bucket_bounds(granularity, to, user.cycle_start_day)[1]
    if (span_end - span_start).days > MAX_SPAN_DAYS:
        raise Invalid("Range is too long (max 3 years)", code="range_too_long")

    buckets: list[list] = []  # [start, end, total, count]
    index: dict[date, int] = {}
    cursor = span_start
    while cursor <= span_end:
        b_start, b_end = _bucket_bounds(granularity, cursor, user.cycle_start_day)
        buckets.append([b_start, b_end, 0, 0])
        d = b_start
        while d <= b_end:
            index[d] = len(buckets) - 1
            d += timedelta(days=1)
        cursor = b_end + timedelta(days=1)
    if len(buckets) > MAX_BUCKETS:
        raise Invalid("Too many periods; narrow the range", code="range_too_long")

    tz = tz_of(user)
    for spent_at, amount, _kind, _cat in _rows(db, user, span_start, span_end, kind, category_ids):
        b = buckets[index[local_date(spent_at, tz)]]
        b[2] += amount
        b[3] += 1

    out = [
        Bucket(start=s, end=e, total_paise=t, count=c, is_partial=e > today)
        for s, e, t, c in buckets
    ]
    complete = [b for b in out if not b.is_partial] or out
    return TotalsOut(
        granularity=granularity,
        date_from=span_start,
        date_to=span_end,
        buckets=out,
        total_paise=sum(b.total_paise for b in out),
        average_per_bucket_paise=sum(b.total_paise for b in complete) // len(complete),
    )


# ---------- category totals vs limits for one cycle ----------


def category_totals(db: Session, user: User, now: datetime, cycle_offset: int) -> CategoryTotalsOut:
    if not -MAX_CYCLES_BACK <= cycle_offset <= 0:
        raise Invalid(f"cycle_offset must be between -{MAX_CYCLES_BACK} and 0")
    today = local_date(now, tz_of(user))
    cycle = cycle_for(today, user.cycle_start_day)
    for _ in range(-cycle_offset):
        cycle = previous_cycle(cycle, user.cycle_start_day)
    plan = finance.plan_for_cycle(db, user, cycle)
    cats = category_spend(db, user, cycle.start, min(cycle.end, today), plan)
    return CategoryTotalsOut(
        cycle_start=cycle.start,
        cycle_end=cycle.end,
        budget_paise=plan.budget_paise if plan else None,
        total_paise=sum(c.spent_paise for c in cats),
        categories=cats,
    )


# ---------- this cycle vs previous cycle at the same day-of-cycle ----------


def compare(db: Session, user: User, now: datetime) -> CompareOut:
    """Compares spending so far with the previous cycle *up to the same day of the cycle*, so
    the 10th of this month is compared with the 10th of last month, not with all of it."""
    tz = tz_of(user)
    today = local_date(now, tz)
    current = cycle_for(today, user.cycle_start_day)
    previous = previous_cycle(current, user.cycle_start_day)
    day_n = (today - current.start).days + 1
    prev_through = min(previous.start + timedelta(days=day_n - 1), previous.end)

    cur_kind: dict[str, int] = defaultdict(int)
    prev_kind: dict[str, int] = defaultdict(int)
    cur_daily: dict[date, int] = defaultdict(int)
    prev_daily: dict[date, int] = defaultdict(int)
    for spent_at, amount, kind, _cat in _rows(db, user, previous.start, today):
        d = local_date(spent_at, tz)
        if d >= current.start:
            cur_daily[d] += amount
            cur_kind[kind.value] += amount
        else:
            prev_daily[d] += amount
            if d <= prev_through:
                prev_kind[kind.value] += amount

    cur_total = sum(cur_daily.values())
    prev_total = sum(v for d, v in prev_daily.items() if d <= prev_through)

    cur_cats = {c.category_id: c for c in category_spend(db, user, current.start, today, None)}
    prev_cats = {
        c.category_id: c for c in category_spend(db, user, previous.start, prev_through, None)
    }
    by_category = [
        CategoryDelta(
            category_id=cid,
            name=(cur_cats.get(cid) or prev_cats[cid]).name,
            current_paise=cur_cats[cid].spent_paise if cid in cur_cats else 0,
            previous_paise=prev_cats[cid].spent_paise if cid in prev_cats else 0,
            change_paise=(cur_cats[cid].spent_paise if cid in cur_cats else 0)
            - (prev_cats[cid].spent_paise if cid in prev_cats else 0),
        )
        for cid in set(cur_cats) | set(prev_cats)
    ]
    by_category.sort(key=lambda c: (-abs(c.change_paise), c.name))

    cumulative = []
    running_cur = running_prev = 0
    for i in range(max(current.length_days, previous.length_days)):
        cur_day = current.start + timedelta(days=i)
        prev_day = previous.start + timedelta(days=i)
        running_cur += cur_daily.get(cur_day, 0)
        running_prev += prev_daily.get(prev_day, 0)
        cumulative.append(
            ComparePoint(
                day=i + 1,
                current_paise=running_cur if cur_day <= today else None,
                previous_paise=running_prev if prev_day <= previous.end else None,
            )
        )

    kinds = [k.value for k in ExpenseKind]
    return CompareOut(
        day_of_cycle=day_n,
        current_start=current.start,
        current_through=today,
        previous_start=previous.start,
        previous_through=prev_through,
        current_paise=cur_total,
        previous_paise=prev_total,
        change_paise=cur_total - prev_total,
        change_ratio=round((cur_total - prev_total) / prev_total, 4) if prev_total else None,
        previous_full_cycle_paise=sum(prev_daily.values()),
        by_kind={
            k: {"current": cur_kind.get(k, 0), "previous": prev_kind.get(k, 0)} for k in kinds
        },
        by_category=by_category,
        cumulative=cumulative,
    )
