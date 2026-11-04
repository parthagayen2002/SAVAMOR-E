import uuid
from datetime import date

from fastapi import APIRouter, Response, status

from app.api.deps import DB, CurrentUser, Now
from app.domain.cycle import cycle_for, local_date
from app.errors import Invalid
from app.schemas.expense import ExpenseOut
from app.schemas.recurring import (
    MarkPaidIn,
    RecurringCreate,
    RecurringOut,
    RecurringPatch,
    UpcomingOut,
)
from app.services import recurring as service
from app.services.expenses import to_out, tz_of

router = APIRouter(prefix="/recurring-expenses", tags=["recurring"])

MAX_UPCOMING_DAYS = 366


@router.get("", response_model=list[RecurringOut])
def list_recurring(user: CurrentUser, db: DB):
    return service.list_rules(db, user)


@router.post("", response_model=RecurringOut, status_code=status.HTTP_201_CREATED)
def create_recurring(body: RecurringCreate, user: CurrentUser, db: DB, now: Now):
    return service.create(db, user, body, now)


@router.get("/upcoming", response_model=UpcomingOut)
def upcoming(user: CurrentUser, db: DB, now: Now, through: date | None = None):
    """Bill occurrences from the start of the current cycle (so overdue ones show) through
    `through` (default: end of the current cycle)."""
    today = local_date(now, tz_of(user))
    cycle = cycle_for(today, user.cycle_start_day)
    window_end = through or cycle.end
    if window_end < cycle.start or (window_end - cycle.start).days > MAX_UPCOMING_DAYS:
        raise Invalid("'through' must be within a year after the current cycle start")
    items = service.occurrences_with_status(db, user, cycle.start, window_end, today)
    return UpcomingOut(
        window_start=cycle.start,
        window_end=window_end,
        items=items,
        unpaid_total_paise=sum(o.amount_paise for o in items if o.status != "paid"),
    )


@router.patch("/{rule_id}", response_model=RecurringOut)
def update_recurring(rule_id: uuid.UUID, body: RecurringPatch, user: CurrentUser, db: DB):
    return service.update_rule(db, user, rule_id, body)


@router.delete("/{rule_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_recurring(rule_id: uuid.UUID, user: CurrentUser, db: DB):
    service.delete_rule(db, user, rule_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{rule_id}/mark-paid", response_model=ExpenseOut, status_code=status.HTTP_201_CREATED)
def mark_paid(rule_id: uuid.UUID, body: MarkPaidIn, user: CurrentUser, db: DB, now: Now):
    return to_out(service.mark_paid(db, user, rule_id, body, now), tz_of(user))
