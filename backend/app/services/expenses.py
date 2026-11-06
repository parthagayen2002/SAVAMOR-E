import base64
import csv
import io
import json
import uuid
from dataclasses import dataclass
from datetime import date, datetime
from zoneinfo import ZoneInfo

from sqlalchemy import and_, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.domain.cycle import local_date, local_noon_utc, local_range_to_utc
from app.domain.enums import ExpenseKind, ExpenseSource
from app.domain.money import paise_to_rupees_str
from app.errors import Conflict, Invalid, NotFound
from app.models import Expense, Tag, User
from app.schemas.expense import ExpenseBulkCreate, ExpenseCreate, ExpenseOut, ExpensePatch
from app.services import categories as category_service
from app.services.common import patch_values

MAX_PAGE = 200


# ---------- helpers ----------


def tz_of(user: User) -> ZoneInfo:
    return ZoneInfo(user.timezone)


def to_out(expense: Expense, tz: ZoneInfo) -> ExpenseOut:
    return ExpenseOut(
        id=expense.id,
        amount_paise=expense.amount_paise,
        spent_at=expense.spent_at,
        local_date=local_date(expense.spent_at, tz),
        time_known=expense.time_known,
        category_id=expense.category_id,
        category_name=expense.category.name,
        merchant=expense.merchant,
        note=expense.note,
        tags=sorted(t.name for t in expense.tags),
        kind=expense.kind,
        source=expense.source,
        recurring_expense_id=expense.recurring_expense_id,
        occurrence_date=expense.occurrence_date,
        is_synthetic=expense.is_synthetic,
        created_at=expense.created_at,
        updated_at=expense.updated_at,
    )


def resolve_when(
    tz: ZoneInfo, now: datetime, spent_at: datetime | None, spent_on: date | None
) -> tuple[datetime, bool]:
    """Returns (UTC instant, time_known). Rejects anything after the end of today (local)."""
    if spent_on is not None:
        instant, known = local_noon_utc(spent_on, tz), False
    elif spent_at is not None:
        aware = spent_at if spent_at.tzinfo else spent_at.replace(tzinfo=tz)
        instant, known = aware, True
    else:
        instant, known = now, True
    if local_date(instant, tz) > local_date(now, tz):
        raise Invalid("Expenses can't be dated in the future", code="future_date")
    return instant, known


def resolve_tags(db: Session, user: User, names: list[str]) -> list[Tag]:
    wanted = list(dict.fromkeys(" ".join(n.split()) for n in names if n.strip()))
    if not wanted:
        return []
    existing = {
        t.name: t
        for t in db.scalars(select(Tag).where(Tag.user_id == user.id, Tag.name.in_(wanted)))
    }
    tags = []
    for name in wanted:
        tag = existing.get(name)
        if tag is None:
            tag = Tag(user_id=user.id, name=name)
            db.add(tag)
        tags.append(tag)
    return tags


def _get_own(db: Session, user: User, expense_id: uuid.UUID) -> Expense:
    expense = db.get(Expense, expense_id)
    if expense is None or expense.user_id != user.id or expense.deleted_at is not None:
        raise NotFound("Expense not found")
    return expense


# ---------- commands ----------


def _build(
    db: Session, user: User, data: ExpenseCreate, now: datetime, source: ExpenseSource
) -> Expense:
    category_service.get_usable(db, user, data.category_id)
    spent_at, time_known = resolve_when(tz_of(user), now, data.spent_at, data.spent_on)
    expense = Expense(
        user_id=user.id,
        amount_paise=data.amount_paise,
        spent_at=spent_at,
        time_known=time_known,
        category_id=data.category_id,
        merchant=data.merchant,
        note=data.note,
        kind=data.kind,
        source=source,
        tags=resolve_tags(db, user, data.tags),
    )
    db.add(expense)
    return expense


def create(db: Session, user: User, data: ExpenseCreate, now: datetime) -> Expense:
    expense = _build(db, user, data, now, ExpenseSource.MANUAL)
    db.commit()
    db.refresh(expense)
    return expense


def create_bulk(db: Session, user: User, data: ExpenseBulkCreate, now: datetime) -> list[Expense]:
    expenses = []
    try:
        for index, item in enumerate(data.items):
            try:
                expenses.append(_build(db, user, item, now, data.source))
            except Invalid as exc:
                exc.data = {**(exc.data or {}), "index": index}
                raise
            db.flush()  # so a tag created by item i is reused by item i+1
        if data.source == ExpenseSource.NL:  # "chai" / "Swiggy" → remember the chosen category
            from app.services import merchant_rules

            for item in data.items:
                merchant_rules.learn(db, user, item.merchant or item.note, item.category_id)
    except Exception:
        db.rollback()
        raise
    db.commit()
    for e in expenses:
        db.refresh(e)
    return expenses


def get(db: Session, user: User, expense_id: uuid.UUID) -> Expense:
    return _get_own(db, user, expense_id)


def update(
    db: Session, user: User, expense_id: uuid.UUID, patch: ExpensePatch, now: datetime
) -> Expense:
    expense = _get_own(db, user, expense_id)
    values = patch_values(patch, nullable={"merchant", "note", "spent_at", "spent_on"})

    if "category_id" in values:
        category_service.get_usable(db, user, values["category_id"])
        expense.category_id = values["category_id"]
    if "kind" in values and values["kind"] != expense.kind:
        if expense.recurring_expense_id is not None:
            raise Invalid("A paid bill must stay 'committed'", code="kind_locked")
        expense.kind = values["kind"]
    if values.get("spent_at") is not None or values.get("spent_on") is not None:
        expense.spent_at, expense.time_known = resolve_when(
            tz_of(user), now, values.get("spent_at"), values.get("spent_on")
        )
    if "tags" in values:
        expense.tags = resolve_tags(db, user, values["tags"])
    for key in ("amount_paise", "merchant", "note"):
        if key in values:
            setattr(expense, key, values[key])
    db.commit()
    db.refresh(expense)
    return expense


def soft_delete(db: Session, user: User, expense_id: uuid.UUID, now: datetime) -> None:
    expense = _get_own(db, user, expense_id)
    expense.deleted_at = now
    db.commit()


def restore(db: Session, user: User, expense_id: uuid.UUID) -> Expense:
    """Undo a delete. Idempotent for expenses that aren't deleted."""
    expense = db.get(Expense, expense_id)
    if expense is None or expense.user_id != user.id:
        raise NotFound("Expense not found")
    if expense.deleted_at is None:
        return expense
    expense.deleted_at = None
    try:
        db.commit()
    except IntegrityError as exc:  # the same bill occurrence was paid again meanwhile
        db.rollback()
        raise Conflict(
            "This bill has been marked paid again since; can't restore", code="already_paid"
        ) from exc
    db.refresh(expense)
    return expense


# ---------- queries ----------


@dataclass
class ExpenseFilters:
    date_from: date | None = None
    date_to: date | None = None
    category_ids: list[uuid.UUID] | None = None
    kind: ExpenseKind | None = None
    tag: str | None = None
    merchant: str | None = None
    q: str | None = None
    min_amount_paise: int | None = None
    max_amount_paise: int | None = None


def _filtered(user: User, f: ExpenseFilters):
    tz = tz_of(user)
    stmt = select(Expense).where(Expense.user_id == user.id, Expense.deleted_at.is_(None))
    if f.date_from and f.date_to and f.date_from > f.date_to:
        raise Invalid("'from' must be on or before 'to'", code="bad_range")
    if f.date_from:
        stmt = stmt.where(Expense.spent_at >= local_range_to_utc(f.date_from, f.date_from, tz)[0])
    if f.date_to:
        stmt = stmt.where(Expense.spent_at < local_range_to_utc(f.date_to, f.date_to, tz)[1])
    if f.category_ids:
        stmt = stmt.where(Expense.category_id.in_(f.category_ids))
    if f.kind:
        stmt = stmt.where(Expense.kind == f.kind)
    if f.tag:
        stmt = stmt.where(Expense.tags.any(Tag.name == f.tag.strip().lower()))
    if f.merchant:
        stmt = stmt.where(func.lower(Expense.merchant) == f.merchant.strip().lower())
    if f.q and f.q.strip():
        needle = f.q.strip().lower()
        stmt = stmt.where(
            or_(
                func.lower(Expense.merchant).contains(needle, autoescape=True),
                func.lower(Expense.note).contains(needle, autoescape=True),
            )
        )
    if f.min_amount_paise is not None:
        stmt = stmt.where(Expense.amount_paise >= f.min_amount_paise)
    if f.max_amount_paise is not None:
        stmt = stmt.where(Expense.amount_paise <= f.max_amount_paise)
    return stmt


def _encode_cursor(expense: Expense) -> str:
    raw = json.dumps([expense.spent_at.isoformat(), expense.id.hex])
    return base64.urlsafe_b64encode(raw.encode()).decode().rstrip("=")


def _decode_cursor(cursor: str) -> tuple[datetime, uuid.UUID]:
    try:
        padded = cursor + "=" * (-len(cursor) % 4)
        when, ident = json.loads(base64.urlsafe_b64decode(padded))
        instant = datetime.fromisoformat(when)
        if instant.tzinfo is None:
            raise ValueError
        return instant, uuid.UUID(ident)
    except (ValueError, TypeError, json.JSONDecodeError) as exc:
        raise Invalid("Invalid cursor", code="bad_cursor") from exc


def list_page(
    db: Session, user: User, f: ExpenseFilters, limit: int, cursor: str | None
) -> tuple[list[Expense], str | None]:
    """Newest first. Keyset pagination on (spent_at, id), stable under inserts."""
    stmt = _filtered(user, f)
    if cursor:
        at, ident = _decode_cursor(cursor)
        stmt = stmt.where(
            or_(Expense.spent_at < at, and_(Expense.spent_at == at, Expense.id < ident))
        )
    stmt = stmt.order_by(Expense.spent_at.desc(), Expense.id.desc()).limit(limit + 1)
    rows = list(db.scalars(stmt).unique())
    has_more = len(rows) > limit
    rows = rows[:limit]
    return rows, (_encode_cursor(rows[-1]) if has_more and rows else None)


def merchants(db: Session, user: User, q: str | None, limit: int = 10) -> list[tuple[str, int]]:
    stmt = (
        select(Expense.merchant, func.count())
        .where(
            Expense.user_id == user.id, Expense.deleted_at.is_(None), Expense.merchant.is_not(None)
        )
        .group_by(Expense.merchant)
        .order_by(func.count().desc(), Expense.merchant)
        .limit(limit)
    )
    if q and q.strip():
        stmt = stmt.where(func.lower(Expense.merchant).contains(q.strip().lower(), autoescape=True))
    return [(name, count) for name, count in db.execute(stmt)]


def tags(db: Session, user: User) -> list[tuple[str, int]]:
    from app.models import expense_tags

    stmt = (
        select(Tag.name, func.count(Expense.id))
        .join(expense_tags, expense_tags.c.tag_id == Tag.id)
        .join(Expense, and_(Expense.id == expense_tags.c.expense_id, Expense.deleted_at.is_(None)))
        .where(Tag.user_id == user.id)
        .group_by(Tag.name)
        .order_by(func.count(Expense.id).desc(), Tag.name)
    )
    return [(name, count) for name, count in db.execute(stmt)]


# ---------- export ----------

CSV_COLUMNS = [
    "date",
    "time",
    "amount_inr",
    "category",
    "merchant",
    "tags",
    "kind",
    "source",
    "note",
]
_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def _safe_cell(value: str) -> str:
    """Neutralise spreadsheet formula injection (CSV opened in Excel/Sheets)."""
    return "'" + value if value.startswith(_FORMULA_PREFIXES) else value


def export_csv(db: Session, user: User, f: ExpenseFilters) -> str:
    tz = tz_of(user)
    stmt = _filtered(user, f).order_by(Expense.spent_at, Expense.id)
    buffer = io.StringIO()
    buffer.write("﻿")  # BOM so Excel reads UTF-8 (Hindi notes, ₹) correctly
    writer = csv.writer(buffer)
    writer.writerow(CSV_COLUMNS)
    for e in db.scalars(stmt).unique():
        local = e.spent_at.astimezone(tz)
        writer.writerow(
            [
                local.date().isoformat(),
                local.strftime("%H:%M") if e.time_known else "",
                paise_to_rupees_str(e.amount_paise),
                _safe_cell(e.category.name),
                _safe_cell(e.merchant or ""),
                _safe_cell(";".join(sorted(t.name for t in e.tags))),
                e.kind.value,
                e.source.value,
                _safe_cell(e.note or ""),
            ]
        )
    return buffer.getvalue()
