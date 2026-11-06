"""Savings and investments: plans and the money put into them (Phase 5E).

Savings are outside the spending budget (D1). Regular contributions (a SIP, an RD instalment,
an LIC premium) also count in "monthly contributions", the amount income must cover after the
budget, alongside savings goals.
"""

import uuid
from datetime import date, datetime

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.domain.commitments import financial_year, fy_label, monthly_equivalent
from app.domain.cycle import Cycle, cycle_for, local_date
from app.domain.enums import Frequency
from app.domain.recurrence import Schedule, is_occurrence, occurrences
from app.errors import Conflict, Invalid, NotFound
from app.models import SavingsEntry, SavingsPlan, User
from app.schemas.commitments import (
    DueOut,
    EntryIn,
    EntryOut,
    SavingsOverviewOut,
    SavingsPlanCreate,
    SavingsPlanOut,
    SavingsPlanPatch,
    SavingsTotals,
)
from app.services.common import patch_values
from app.services.expenses import tz_of

MAX_PLANS = 50
NULLABLE = {
    "provider",
    "amount_paise",
    "frequency",
    "due_day",
    "due_month",
    "end_date",
    "current_value_paise",
    "cover_paise",
}


def _today(user: User, now: datetime) -> date:
    return local_date(now, tz_of(user))


def schedule_of(plan: SavingsPlan) -> Schedule | None:
    if plan.amount_paise is None or plan.frequency is None or plan.due_day is None:
        return None
    return Schedule(
        frequency=Frequency(plan.frequency),
        day=plan.due_day,
        month=plan.due_month,
        active_from=plan.start_date,
        active_to=plan.end_date,
    )


def _get_own(db: Session, user: User, plan_id: uuid.UUID) -> SavingsPlan:
    plan = db.get(SavingsPlan, plan_id)
    if plan is None or plan.user_id != user.id:
        raise NotFound("Savings plan not found")
    return plan


def _sum_between(entries: list[SavingsEntry], first: date, last: date) -> int:
    return sum(e.amount_paise for e in entries if first <= e.saved_on <= last)


def plan_out(plan: SavingsPlan, today: date, cycle: Cycle) -> SavingsPlanOut:
    fy_start, fy_end = financial_year(today)
    entries = plan.entries
    put_in = plan.opening_paise + sum(e.amount_paise for e in entries)
    schedule = schedule_of(plan)
    due: list[DueOut] = []
    if schedule is not None and plan.is_active:
        by_occurrence = {e.occurrence_date: e for e in entries if e.occurrence_date}
        for day in occurrences(schedule, cycle.start, cycle.end):
            entry = by_occurrence.get(day)
            status = "saved" if entry else ("upcoming" if day >= today else "not_marked")
            due.append(
                DueOut(occurrence_date=day, status=status, entry_id=entry.id if entry else None)
            )
    return SavingsPlanOut(
        id=plan.id,
        name=plan.name,
        kind=plan.kind,
        provider=plan.provider,
        amount_paise=plan.amount_paise,
        frequency=plan.frequency,
        due_day=plan.due_day,
        due_month=plan.due_month,
        start_date=plan.start_date,
        end_date=plan.end_date,
        opening_paise=plan.opening_paise,
        current_value_paise=plan.current_value_paise,
        value_as_of=plan.value_as_of,
        cover_paise=plan.cover_paise,
        is_active=plan.is_active,
        put_in_paise=put_in,
        this_cycle_paise=_sum_between(entries, cycle.start, cycle.end),
        this_fy_paise=_sum_between(entries, fy_start, fy_end),
        monthly_equivalent_paise=_monthly(plan),
        value_change_paise=(
            plan.current_value_paise - put_in if plan.current_value_paise is not None else None
        ),
        due_this_cycle=due,
        recent_entries=[EntryOut.model_validate(e) for e in entries[:5]],
        entries_count=len(entries),
    )


def _monthly(plan: SavingsPlan) -> int:
    if not plan.is_active or schedule_of(plan) is None:
        return 0
    return monthly_equivalent(plan.amount_paise, Frequency(plan.frequency))


def _plans(db: Session, user: User) -> list[SavingsPlan]:
    return list(
        db.scalars(
            select(SavingsPlan)
            .where(SavingsPlan.user_id == user.id)
            .order_by(SavingsPlan.is_active.desc(), SavingsPlan.name)
        )
    )


def monthly_total(db: Session, user: User) -> int:
    """Regular contributions per month, for the "income covers budget + savings" check."""
    return sum(_monthly(p) for p in _plans(db, user))


def overview(db: Session, user: User, now: datetime) -> SavingsOverviewOut:
    today = _today(user, now)
    cycle = cycle_for(today, user.cycle_start_day)
    plans = [plan_out(p, today, cycle) for p in _plans(db, user)]
    valued = [p for p in plans if p.current_value_paise is not None]
    return SavingsOverviewOut(
        plans=plans,
        totals=SavingsTotals(
            this_cycle_paise=sum(p.this_cycle_paise for p in plans),
            this_fy_paise=sum(p.this_fy_paise for p in plans),
            put_in_paise=sum(p.put_in_paise for p in plans),
            regular_monthly_paise=sum(p.monthly_equivalent_paise for p in plans),
            value_paise=sum(p.current_value_paise for p in valued) if valued else None,
            value_known_for=len(valued),
            cover_paise=sum(p.cover_paise or 0 for p in plans if p.is_active),
        ),
        cycle_start=cycle.start,
        cycle_end=cycle.end,
        fy_label=fy_label(today),
    )


def get(db: Session, user: User, plan_id: uuid.UUID, now: datetime) -> SavingsPlanOut:
    today = _today(user, now)
    return plan_out(_get_own(db, user, plan_id), today, cycle_for(today, user.cycle_start_day))


def create(db: Session, user: User, data: SavingsPlanCreate, now: datetime) -> SavingsPlan:
    if len(_plans(db, user)) >= MAX_PLANS:
        raise Conflict(f"You can track up to {MAX_PLANS} plans.", code="too_many_plans")
    today = _today(user, now)
    values = data.model_dump()
    values["start_date"] = values["start_date"] or today
    if values["end_date"] and values["end_date"] < values["start_date"]:
        raise Invalid("end_date must be on or after start_date", code="bad_range")
    plan = SavingsPlan(
        user_id=user.id,
        **values,
        value_as_of=today if values["current_value_paise"] is not None else None,
    )
    db.add(plan)
    db.commit()
    db.refresh(plan)
    return plan


def update(
    db: Session, user: User, plan_id: uuid.UUID, patch: SavingsPlanPatch, now: datetime
) -> SavingsPlan:
    plan = _get_own(db, user, plan_id)
    values = patch_values(patch, nullable=NULLABLE)
    current = {k: getattr(plan, k) for k in SavingsPlanCreate.model_fields}
    try:
        validated = SavingsPlanCreate.model_validate(current | values)
    except ValidationError as exc:
        raise Invalid(exc.errors()[0]["msg"].removeprefix("Value error, "), code="invalid") from exc
    if (
        "current_value_paise" in values
        and values["current_value_paise"] != plan.current_value_paise
    ):
        plan.value_as_of = _today(user, now) if values["current_value_paise"] is not None else None
    for key in values:
        setattr(plan, key, getattr(validated, key))
    db.commit()
    db.refresh(plan)
    return plan


def delete(db: Session, user: User, plan_id: uuid.UUID) -> None:
    """Deletes the plan and its recorded contributions. Spending is untouched."""
    db.delete(_get_own(db, user, plan_id))
    db.commit()


def add_entry(
    db: Session, user: User, plan_id: uuid.UUID, data: EntryIn, now: datetime
) -> SavingsEntry:
    plan = _get_own(db, user, plan_id)
    today = _today(user, now)
    occurrence = data.occurrence_date
    if occurrence is not None:
        schedule = schedule_of(plan)
        if schedule is None or not is_occurrence(schedule, occurrence):
            raise Invalid(
                f"{occurrence.isoformat()} is not a due date of '{plan.name}'",
                code="not_an_occurrence",
            )
    amount = data.amount_paise or plan.amount_paise
    if amount is None:
        raise Invalid("How much did you put in?", code="amount_required")
    saved_on = data.saved_on or (occurrence if occurrence and occurrence <= today else today)
    if saved_on > today:
        raise Invalid("That date is in the future.", code="future_date")
    entry = SavingsEntry(
        plan_id=plan.id,
        user_id=user.id,
        amount_paise=amount,
        saved_on=saved_on,
        occurrence_date=occurrence,
        note=data.note,
    )
    db.add(entry)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise Conflict("Already marked as saved.", code="already_saved") from exc
    db.refresh(entry)
    return entry


def delete_entry(db: Session, user: User, plan_id: uuid.UUID, entry_id: uuid.UUID) -> None:
    plan = _get_own(db, user, plan_id)
    entry = db.get(SavingsEntry, entry_id)
    if entry is None or entry.plan_id != plan.id:
        raise NotFound("Entry not found")
    db.delete(entry)
    db.commit()
