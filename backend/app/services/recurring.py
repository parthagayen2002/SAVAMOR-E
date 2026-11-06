import uuid
from datetime import date, datetime

from pydantic import ValidationError
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.domain.cycle import local_date
from app.domain.enums import ExpenseKind, ExpenseSource
from app.domain.recurrence import Schedule, is_occurrence, occurrences
from app.errors import Conflict, Invalid, NotFound
from app.models import Expense, RecurringExpense, User
from app.schemas.recurring import (
    MarkPaidIn,
    OccurrenceOut,
    RecurringCreate,
    RecurringOut,
    RecurringPatch,
)
from app.services import categories as category_service
from app.services.common import patch_values
from app.services.expenses import resolve_when, tz_of


def schedule_of(rule: RecurringExpense) -> Schedule:
    return Schedule(
        frequency=rule.frequency,
        day=rule.due_day,
        month=rule.due_month,
        active_from=rule.start_date,
        active_to=rule.end_date,
    )


def _get_own(db: Session, user: User, rule_id: uuid.UUID) -> RecurringExpense:
    rule = db.get(RecurringExpense, rule_id)
    if rule is None or rule.user_id != user.id:
        raise NotFound("Recurring expense not found")
    return rule


def list_rules(db: Session, user: User) -> list[RecurringExpense]:
    return list(
        db.scalars(
            select(RecurringExpense)
            .where(RecurringExpense.user_id == user.id)
            .order_by(RecurringExpense.is_active.desc(), RecurringExpense.name)
        )
    )


def create(db: Session, user: User, data: RecurringCreate, now: datetime) -> RecurringExpense:
    category_service.get_usable(db, user, data.category_id)
    values = data.model_dump()
    values["start_date"] = values["start_date"] or local_date(now, tz_of(user))
    if values["end_date"] and values["end_date"] < values["start_date"]:
        raise Invalid("end_date must be on or after start_date", code="bad_range")
    rule = RecurringExpense(user_id=user.id, **values)
    db.add(rule)
    db.commit()
    return rule


def update_rule(
    db: Session, user: User, rule_id: uuid.UUID, patch: RecurringPatch
) -> RecurringExpense:
    rule = _get_own(db, user, rule_id)
    values = patch_values(
        patch,
        nullable={
            "merchant",
            "due_month",
            "end_date",
            "provider",
            "cover_paise",
            "loan_amount_paise",
            "emi_total",
        },
    )
    merged = RecurringOut.model_validate(rule).model_dump() | values
    try:
        validated = RecurringCreate.model_validate(merged)  # re-run cross-field rules
    except ValidationError as exc:
        raise Invalid(exc.errors()[0]["msg"].removeprefix("Value error, "), code="invalid") from exc
    if "category_id" in values:
        category_service.get_usable(db, user, validated.category_id)
    for key in values:
        setattr(rule, key, getattr(validated, key))
    db.commit()
    return rule


def delete_rule(db: Session, user: User, rule_id: uuid.UUID) -> None:
    """Deletes the rule; its past payments stay as ordinary committed expenses."""
    rule = _get_own(db, user, rule_id)
    db.execute(
        update(Expense)
        .where(Expense.recurring_expense_id == rule.id)
        .values(recurring_expense_id=None, occurrence_date=None)
    )
    db.delete(rule)
    db.commit()


def occurrences_with_status(
    db: Session, user: User, window_start: date, window_end: date, today: date
) -> list[OccurrenceOut]:
    rules = [r for r in list_rules(db, user) if r.is_active]
    if not rules:
        return []
    payments = {
        (e.recurring_expense_id, e.occurrence_date): e
        for e in db.scalars(
            select(Expense).where(
                Expense.user_id == user.id,
                Expense.deleted_at.is_(None),
                Expense.recurring_expense_id.in_([r.id for r in rules]),
                Expense.occurrence_date.between(window_start, window_end),
            )
        ).unique()
    }
    items: list[OccurrenceOut] = []
    for rule in rules:
        for due in occurrences(schedule_of(rule), window_start, window_end):
            paid = payments.get((rule.id, due))
            status = "paid" if paid else ("overdue" if due < today else "unpaid")
            items.append(
                OccurrenceOut(
                    recurring_expense_id=rule.id,
                    name=rule.name,
                    category_id=rule.category_id,
                    amount_paise=rule.amount_paise,
                    due_date=due,
                    status=status,
                    bill_type=rule.bill_type,
                    expense_id=paid.id if paid else None,
                    paid_amount_paise=paid.amount_paise if paid else None,
                    paid_at=paid.spent_at if paid else None,
                )
            )
    items.sort(key=lambda o: (o.due_date, o.name))
    return items


def mark_paid(
    db: Session, user: User, rule_id: uuid.UUID, data: MarkPaidIn, now: datetime
) -> Expense:
    rule = _get_own(db, user, rule_id)
    if not is_occurrence(schedule_of(rule), data.occurrence_date):
        raise Invalid(
            f"{data.occurrence_date.isoformat()} is not a due date of '{rule.name}'",
            code="not_an_occurrence",
        )
    existing = db.scalar(
        select(Expense.id).where(
            Expense.recurring_expense_id == rule.id,
            Expense.occurrence_date == data.occurrence_date,
            Expense.deleted_at.is_(None),
        )
    )
    if existing is not None:
        raise Conflict(
            "This bill is already marked paid",
            code="already_paid",
            data={"expense_id": str(existing)},
        )
    spent_at, time_known = resolve_when(tz_of(user), now, data.spent_at, None)
    expense = Expense(
        user_id=user.id,
        amount_paise=data.amount_paise or rule.amount_paise,
        spent_at=spent_at,
        time_known=time_known,
        category_id=rule.category_id,
        merchant=rule.merchant or rule.name,
        kind=ExpenseKind.COMMITTED,
        source=ExpenseSource.RECURRING,
        recurring_expense_id=rule.id,
        occurrence_date=data.occurrence_date,
    )
    db.add(expense)
    try:
        db.commit()
    except IntegrityError as exc:  # concurrent double-tap
        db.rollback()
        raise Conflict("This bill is already marked paid", code="already_paid") from exc
    db.refresh(expense)
    return expense
