"""Trip plan: trips with their own budget, their expenses and the user's own kinds.

Separate from the monthly money on purpose: no other service reads these tables.
"""

import uuid
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.domain.cycle import local_date
from app.domain.trips import BUILT_IN_KINDS, BY_KEY, section_of, trip_days
from app.errors import Conflict, Invalid, NotFound
from app.models import Trip, TripExpense, TripKind, User
from app.schemas.trip import (
    KindTotal,
    TripCreate,
    TripDetailOut,
    TripExpenseCreate,
    TripExpenseOut,
    TripExpensePatch,
    TripKindCreate,
    TripKindOut,
    TripOut,
    TripPatch,
    TripSection,
)
from app.services.expenses import tz_of


def get_own(db: Session, user: User, trip_id: uuid.UUID) -> Trip:
    trip = db.get(Trip, trip_id)
    if trip is None or trip.user_id != user.id:
        raise NotFound("Trip not found")
    return trip


def _check_dates(trip: Trip) -> None:
    if trip.end_date < trip.start_date:
        raise Invalid("The trip can't end before it starts", code="end_before_start")


def _totals(db: Session, trip_ids: list[uuid.UUID]) -> dict[uuid.UUID, tuple[int, int]]:
    """(spent, count) per trip, deleted expenses left out."""
    if not trip_ids:
        return {}
    rows = db.execute(
        select(TripExpense.trip_id, func.sum(TripExpense.amount_paise), func.count())
        .where(TripExpense.trip_id.in_(trip_ids), TripExpense.deleted_at.is_(None))
        .group_by(TripExpense.trip_id)
    ).all()
    return {trip_id: (int(spent), count) for trip_id, spent, count in rows}


def _fields(trip: Trip, spent: int, count: int) -> dict:
    return {
        "id": trip.id,
        "name": trip.name,
        "destination": trip.destination,
        "start_date": trip.start_date,
        "end_date": trip.end_date,
        "budget_paise": trip.budget_paise,
        "note": trip.note,
        "days": trip_days(trip.start_date, trip.end_date),
        "spent_paise": spent,
        "left_paise": trip.budget_paise - spent,
        "expense_count": count,
    }


def trip_out(db: Session, trip: Trip) -> TripOut:
    return TripOut(**_fields(trip, *_totals(db, [trip.id]).get(trip.id, (0, 0))))


def list_trips(db: Session, user: User) -> list[TripOut]:
    trips = list(
        db.scalars(
            select(Trip)
            .where(Trip.user_id == user.id)
            .order_by(Trip.start_date.desc(), Trip.created_at.desc())
        )
    )
    totals = _totals(db, [t.id for t in trips])
    return [TripOut(**_fields(t, *totals.get(t.id, (0, 0)))) for t in trips]


def create(db: Session, user: User, body: TripCreate) -> Trip:
    trip = Trip(user_id=user.id, **body.model_dump())
    _check_dates(trip)
    db.add(trip)
    db.commit()
    db.refresh(trip)
    return trip


def update_trip(db: Session, user: User, trip_id: uuid.UUID, body: TripPatch) -> Trip:
    trip = get_own(db, user, trip_id)
    fields = body.model_dump(exclude_unset=True)
    for key in ("name", "start_date", "end_date", "budget_paise"):  # null: leave as is
        if key in fields and fields[key] is None:
            del fields[key]
    for key, value in fields.items():
        setattr(trip, key, value)
    _check_dates(trip)
    db.commit()
    db.refresh(trip)
    return trip


def delete(db: Session, user: User, trip_id: uuid.UUID) -> None:
    db.delete(get_own(db, user, trip_id))
    db.commit()


def custom_kinds(db: Session, user: User) -> dict[uuid.UUID, TripKind]:
    return {k.id: k for k in db.scalars(select(TripKind).where(TripKind.user_id == user.id))}


def expense_out(expense: TripExpense, kinds: dict[uuid.UUID, TripKind]) -> TripExpenseOut:
    custom = kinds.get(expense.custom_kind_id) if expense.custom_kind_id else None
    built_in = BY_KEY.get(expense.kind, BY_KEY["other"])
    return TripExpenseOut(
        id=expense.id,
        amount_paise=expense.amount_paise,
        day=expense.day,
        kind=expense.kind,
        custom_kind_id=custom.id if custom else None,
        kind_name=custom.name if custom else built_in.name,
        kind_emoji=custom.emoji if custom else built_in.emoji,
        note=expense.note,
        created_at=expense.created_at,
    )


def detail(db: Session, user: User, trip: Trip) -> TripDetailOut:
    expenses = list(
        db.scalars(
            select(TripExpense)
            .where(TripExpense.trip_id == trip.id, TripExpense.deleted_at.is_(None))
            .order_by(TripExpense.created_at.desc(), TripExpense.id)
        )
    )
    kinds = custom_kinds(db, user)
    outs = [expense_out(e, kinds) for e in expenses]

    sections: dict[int, TripSection] = {}
    by_kind: dict[str, KindTotal] = {}
    for out in outs:
        s = section_of(out.day, trip.start_date, trip.end_date)
        if s.order not in sections:
            day = trip.start_date + timedelta(days=s.day_number - 1) if s.day_number else None
            sections[s.order] = TripSection(
                key=s.key,
                day_number=s.day_number,
                date=day,
                label=s.label,
                total_paise=0,
                expenses=[],
            )
        section = sections[s.order]
        section.total_paise += out.amount_paise
        section.expenses.append(out)

        kind_id = str(out.custom_kind_id) if out.custom_kind_id else out.kind
        total = by_kind.setdefault(
            kind_id,
            KindTotal(kind_id=kind_id, name=out.kind_name, emoji=out.kind_emoji, total_paise=0),
        )
        total.total_paise += out.amount_paise

    spent = sum(o.amount_paise for o in outs)
    return TripDetailOut(
        **_fields(trip, spent, len(outs)),
        by_kind=sorted(by_kind.values(), key=lambda k: (-k.total_paise, k.name)),
        sections=[sections[order] for order in sorted(sections)],
    )


# ---------- trip expenses ----------


# A trip abroad puts the phone in another time zone than the profile's, so the phone's
# today can be ahead of the profile's. Refuse only a day that is in the future
# everywhere on Earth: the latest local time anywhere is UTC+14.
LATEST_UTC_OFFSET = timedelta(hours=14)


def _check_day(day: date, now: datetime) -> None:
    if day > (now.astimezone(UTC) + LATEST_UTC_OFFSET).date():
        raise Invalid("Trip expenses can't be dated in the future", code="future_date")


def _own_kind(db: Session, user: User, kind_id: uuid.UUID) -> TripKind:
    kind = db.get(TripKind, kind_id)
    if kind is None or kind.user_id != user.id:
        raise Invalid("That kind doesn't exist", code="kind_unknown")
    return kind


def _get_expense(db: Session, user: User, trip_id: uuid.UUID, expense_id: uuid.UUID) -> TripExpense:
    trip = get_own(db, user, trip_id)
    expense = db.get(TripExpense, expense_id)
    if expense is None or expense.trip_id != trip.id:
        raise NotFound("Trip expense not found")
    return expense


def _expense_result(db: Session, user: User, expense: TripExpense) -> TripExpenseOut:
    db.commit()
    db.refresh(expense)
    return expense_out(expense, custom_kinds(db, user))


def add_expense(
    db: Session, user: User, trip_id: uuid.UUID, body: TripExpenseCreate, now: datetime
) -> TripExpenseOut:
    trip = get_own(db, user, trip_id)
    day = body.day or local_date(now, tz_of(user))
    _check_day(day, now)
    if body.custom_kind_id:
        _own_kind(db, user, body.custom_kind_id)
    expense = TripExpense(
        trip_id=trip.id,
        user_id=user.id,
        amount_paise=body.amount_paise,
        day=day,
        kind="other" if body.custom_kind_id else body.kind,
        custom_kind_id=body.custom_kind_id,
        note=body.note,
    )
    db.add(expense)
    return _expense_result(db, user, expense)


def update_expense(
    db: Session,
    user: User,
    trip_id: uuid.UUID,
    expense_id: uuid.UUID,
    body: TripExpensePatch,
    now: datetime,
) -> TripExpenseOut:
    expense = _get_expense(db, user, trip_id, expense_id)
    fields = body.model_dump(exclude_unset=True)
    if fields.get("amount_paise") is not None:
        expense.amount_paise = fields["amount_paise"]
    if fields.get("day") is not None:
        _check_day(fields["day"], now)
        expense.day = fields["day"]
    if "note" in fields:
        expense.note = fields["note"]
    if fields.get("custom_kind_id") is not None:
        expense.custom_kind_id = _own_kind(db, user, fields["custom_kind_id"]).id
        expense.kind = "other"
    elif fields.get("kind") is not None:  # a built-in kind replaces any custom one
        expense.kind, expense.custom_kind_id = fields["kind"], None
    elif "custom_kind_id" in fields:
        expense.custom_kind_id = None
    return _expense_result(db, user, expense)


def delete_expense(
    db: Session, user: User, trip_id: uuid.UUID, expense_id: uuid.UUID, now: datetime
) -> None:
    expense = _get_expense(db, user, trip_id, expense_id)
    if expense.deleted_at is None:
        expense.deleted_at = now
        db.commit()


def restore_expense(
    db: Session, user: User, trip_id: uuid.UUID, expense_id: uuid.UUID
) -> TripExpenseOut:
    """Undo a delete. Idempotent for expenses that aren't deleted."""
    expense = _get_expense(db, user, trip_id, expense_id)
    expense.deleted_at = None
    return _expense_result(db, user, expense)


# ---------- kinds ----------


def _kind_out(kind: TripKind) -> TripKindOut:
    return TripKindOut(id=str(kind.id), name=kind.name, emoji=kind.emoji, custom=True)


def list_kinds(db: Session, user: User) -> list[TripKindOut]:
    """The built-in kinds in their fixed order, then the user's own by name."""
    built_in = [
        TripKindOut(id=k.key, name=k.name, emoji=k.emoji, custom=False) for k in BUILT_IN_KINDS
    ]
    own = sorted(custom_kinds(db, user).values(), key=lambda k: k.name.lower())
    return built_in + [_kind_out(k) for k in own]


def add_kind(db: Session, user: User, body: TripKindCreate) -> TripKindOut:
    taken = {k.name.lower() for k in BUILT_IN_KINDS} | {
        k.name.lower() for k in custom_kinds(db, user).values()
    }
    if body.name.lower() in taken:
        raise Conflict(f"There's already a kind called {body.name}", code="kind_exists")
    kind = TripKind(user_id=user.id, name=body.name, emoji=body.emoji)
    db.add(kind)
    db.commit()
    db.refresh(kind)
    return _kind_out(kind)


def delete_kind(db: Session, user: User, kind_id: uuid.UUID) -> None:
    """Its expenses (deleted ones too, so Undo still works) move to Other first."""
    kind = db.get(TripKind, kind_id)
    if kind is None or kind.user_id != user.id:
        raise NotFound("Kind not found")
    db.execute(
        update(TripExpense)
        .where(TripExpense.custom_kind_id == kind.id)
        .values(kind="other", custom_kind_id=None)
    )
    db.delete(kind)
    db.commit()
