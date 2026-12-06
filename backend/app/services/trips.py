"""Trip plan: trips with their own budget, their expenses and the user's own kinds.

Separate from the monthly money on purpose: no other service reads these tables.
"""

import uuid
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.domain.trips import BY_KEY, section_of, trip_days
from app.errors import Invalid, NotFound
from app.models import Trip, TripExpense, TripKind, User
from app.schemas.trip import (
    KindTotal,
    TripCreate,
    TripDetailOut,
    TripExpenseOut,
    TripOut,
    TripPatch,
    TripSection,
)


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


def update(db: Session, user: User, trip_id: uuid.UUID, body: TripPatch) -> Trip:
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
