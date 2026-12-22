"""Typed shorthand, and SMS / CSV / bill-photo imports with a review step (D7: nothing is saved
unconfirmed).

Flow for imports: parse → stored as a batch of rows → the user fixes or skips rows → confirm
creates the expenses and learns "this shop is that category" for next time.

Duplicates are flagged, not dropped (the user can still import one):
- the same bank reference (or amount + day + shop + account) was imported before, or appears
  twice in this batch;
- an expense with the same amount on the same day (and the same shop, when both have one)
  already exists, e.g. typed in by hand.
"""

import hashlib
import uuid
from collections import defaultdict
from datetime import date, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.cycle import local_date, local_noon_utc, local_range_to_utc
from app.domain.enums import ExpenseKind, ExpenseSource
from app.domain.parsing.bill import parse_bill
from app.domain.parsing.categorize import merchant_key
from app.domain.parsing.natural import parse_natural
from app.domain.parsing.sms import parse_sms, split_messages
from app.domain.parsing.statement import StatementError, parse_statement
from app.errors import Conflict, Invalid, NotFound
from app.models import Category, Expense, ImportBatch, ImportRow, User
from app.schemas.imports import (
    ConfirmOut,
    DraftOut,
    ImportBatchOut,
    ImportBatchSummary,
    ImportRowOut,
    ImportRowPatch,
    NaturalOut,
)
from app.services import categories as category_service
from app.services import merchant_rules
from app.services.expenses import tz_of

MAX_SMS = 200
STATUSES = ("ready", "needs_review", "duplicate", "skipped", "imported")

EXPLAIN = {
    "otp": "A one-time password, not a payment.",
    "failed": "The payment failed, so no money left the account.",
    "request": "A money request, not a payment.",
    "reminder": "A reminder or statement, not a payment.",
    "offer": "An offer or advert.",
    "no_transaction_words": "Doesn't look like a transaction.",
    "money_in": "Money in, not an expense.",
    "credit": "Money in, not an expense.",
    "no_amount": "No amount found: add it to import this row.",
    "duplicate": "Looks like an expense you already have. Import it anyway if it's different.",
}


# ---------- typed shorthand ----------


def parse_text(db: Session, user: User, text: str, now: datetime) -> NaturalOut:
    today = local_date(now, tz_of(user))
    drafts = []
    for d in parse_natural(text, today):
        category, source = merchant_rules.resolve(db, user, d.merchant or d.description, d.text)
        drafts.append(
            DraftOut(
                text=d.text,
                amount_paise=d.amount_paise,
                spent_on=d.date,
                merchant=d.merchant,
                note=d.description,
                category_id=category.id if category else None,
                category_name=category.name if category else None,
                category_source=source,
                confidence=d.confidence,
                problems=d.problems,
            )
        )
    return NaturalOut(drafts=drafts)


# ---------- imports ----------


def _hash(user: User, amount, day, merchant, account, reference) -> str:
    basis = (
        f"ref:{reference}"
        if reference
        else f"{amount}:{day}:{merchant_key(merchant) if merchant else ''}:{account or ''}"
    )
    return hashlib.sha256(f"{user.id}|{basis}".encode()).hexdigest()


def _store(db: Session, user: User, source: str, filename: str | None, items, now) -> ImportBatch:
    """items: (raw_text, parsed) where parsed has kind, reason, amount_paise, date, merchant,
    merchant_raw, account, reference and confidence (SMS or statement rows)."""
    today = local_date(now, tz_of(user))
    batch = ImportBatch(user_id=user.id, source=source, filename=filename, status="open")
    db.add(batch)
    db.flush()

    rows: list[ImportRow] = []
    for position, (raw, p) in enumerate(items):
        day = min(p.date or today, today)
        row = ImportRow(
            batch_id=batch.id,
            user_id=user.id,
            position=position,
            raw_text=raw[:4000],
            kind=p.kind,
            reason=p.reason if p.kind != "credit" else (p.reason or "credit"),
            amount_paise=p.amount_paise,
            spent_on=day if p.kind == "debit" else p.date,
            merchant=(p.merchant or None) and p.merchant[:100],
            merchant_raw=(p.merchant_raw or None) and p.merchant_raw[:200],
            account=getattr(p, "account", None),
            reference=p.reference,
            confidence=getattr(p, "confidence", 0.8 if p.amount_paise else 0.0),
            category_source="none",
            status="skipped",
        )
        if p.kind == "debit":
            category, source_kind = merchant_rules.resolve(db, user, p.merchant, p.merchant_raw)
            row.category_id = category.id if category else None
            row.category_source = source_kind
            if p.amount_paise is None:
                row.status, row.reason = "needs_review", "no_amount"
            else:
                row.status = "ready"
                row.dedupe_hash = _hash(
                    user, p.amount_paise, day, p.merchant, row.account, p.reference
                )
        rows.append(row)
    _mark_duplicates(db, user, rows)
    db.add_all(rows)
    db.commit()
    db.refresh(batch)
    return batch


def _mark_duplicates(db: Session, user: User, rows: list[ImportRow]) -> None:
    ready = [r for r in rows if r.status == "ready"]
    if not ready:
        return
    hashes = {r.dedupe_hash for r in ready}
    imported_before = set(
        db.scalars(
            select(ImportRow.dedupe_hash).where(
                ImportRow.user_id == user.id,
                ImportRow.status == "imported",
                ImportRow.dedupe_hash.in_(hashes),
            )
        )
    )
    first, last = min(r.spent_on for r in ready), max(r.spent_on for r in ready)
    start, end = local_range_to_utc(first, last, tz_of(user))
    existing: dict[tuple[int, date], list[Expense]] = defaultdict(list)
    for e in db.scalars(
        select(Expense).where(
            Expense.user_id == user.id,
            Expense.deleted_at.is_(None),
            Expense.spent_at >= start,
            Expense.spent_at < end,
        )
    ):
        existing[(e.amount_paise, local_date(e.spent_at, tz_of(user)))].append(e)

    seen: set[str] = set()
    for r in ready:
        twin = None
        for e in existing.get((r.amount_paise, r.spent_on), []):
            if not (e.merchant and r.merchant) or merchant_key(e.merchant) == merchant_key(
                r.merchant
            ):
                twin = e
                break
        if r.dedupe_hash in imported_before or r.dedupe_hash in seen or twin is not None:
            r.status, r.reason = "duplicate", "duplicate"
            r.duplicate_of_expense_id = twin.id if twin else None
        seen.add(r.dedupe_hash)


def create_from_sms(db: Session, user: User, text: str, now: datetime) -> ImportBatch:
    messages = split_messages(text)
    if len(messages) > MAX_SMS:
        raise Invalid(f"Paste at most {MAX_SMS} messages at a time.", code="too_many_messages")
    today = local_date(now, tz_of(user))
    return _store(db, user, "sms", None, [(m, parse_sms(m, today)) for m in messages], now)


def create_from_bill(db: Session, user: User, text: str, now: datetime) -> ImportBatch:
    """One photographed bill (its text, read on the phone) → one row to check (D34)."""
    if not text.strip():
        raise Invalid(
            "No writing was found in that photo. Try again with the whole bill in good light.",
            code="bill_unreadable",
        )
    today = local_date(now, tz_of(user))
    return _store(db, user, "bill", None, [(text.strip(), parse_bill(text, today))], now)


def create_from_csv(
    db: Session, user: User, filename: str | None, content: str, now: datetime
) -> ImportBatch:
    try:
        rows = parse_statement(content)
    except StatementError as exc:
        raise Invalid(str(exc), code="statement_unreadable") from exc
    if not rows:
        raise Invalid("No transactions found in this file.", code="statement_empty")
    return _store(db, user, "csv", filename, [(r.raw_text, r) for r in rows], now)


def _own_batch(db: Session, user: User, batch_id: uuid.UUID) -> ImportBatch:
    batch = db.get(ImportBatch, batch_id)
    if batch is None or batch.user_id != user.id:
        raise NotFound("Import not found")
    return batch


def _counts(batch: ImportBatch) -> dict[str, int]:
    counts = dict.fromkeys(STATUSES, 0)
    for r in batch.rows:
        counts[r.status] += 1
    return counts


def to_out(db: Session, batch: ImportBatch) -> ImportBatchOut:
    ids = {r.category_id for r in batch.rows if r.category_id}
    names = {c.id: c.name for c in db.scalars(select(Category).where(Category.id.in_(ids)))}
    return ImportBatchOut(
        id=batch.id,
        source=batch.source,
        filename=batch.filename,
        status=batch.status,
        created_at=batch.created_at,
        counts=_counts(batch),
        rows=[
            ImportRowOut(
                id=r.id,
                position=r.position,
                raw_text=r.raw_text,
                kind=r.kind,
                reason=r.reason,
                explanation=EXPLAIN.get(r.reason) if r.status != "imported" else None,
                amount_paise=r.amount_paise,
                spent_on=r.spent_on,
                merchant=r.merchant,
                account=r.account,
                reference=r.reference,
                category_id=r.category_id,
                category_name=names.get(r.category_id),
                category_source=r.category_source,
                confidence=r.confidence,
                status=r.status,
                duplicate_of_expense_id=r.duplicate_of_expense_id,
                expense_id=r.expense_id,
            )
            for r in batch.rows
        ],
    )


def get_batch(db: Session, user: User, batch_id: uuid.UUID) -> ImportBatchOut:
    return to_out(db, _own_batch(db, user, batch_id))


def list_batches(db: Session, user: User, limit: int = 10) -> list[ImportBatchSummary]:
    batches = db.scalars(
        select(ImportBatch)
        .where(ImportBatch.user_id == user.id)
        .order_by(ImportBatch.created_at.desc())
        .limit(limit)
    ).all()
    return [
        ImportBatchSummary(
            id=b.id,
            source=b.source,
            filename=b.filename,
            status=b.status,
            created_at=b.created_at,
            counts=_counts(b),
        )
        for b in batches
    ]


def patch_row(
    db: Session, user: User, batch_id: uuid.UUID, row_id: uuid.UUID, patch: ImportRowPatch, now
) -> ImportBatchOut:
    batch = _own_batch(db, user, batch_id)
    row = next((r for r in batch.rows if r.id == row_id), None)
    if row is None:
        raise NotFound("Row not found")
    if row.status == "imported":
        raise Conflict("This row is already imported", code="row_imported")
    values = patch.model_dump(exclude_unset=True)
    if "amount_paise" in values and values["amount_paise"] is not None:
        row.amount_paise = values["amount_paise"]
    if values.get("spent_on") is not None:
        if values["spent_on"] > local_date(now, tz_of(user)):
            raise Invalid("The date can't be in the future", code="date_in_future")
        row.spent_on = values["spent_on"]
    if "merchant" in values:
        row.merchant = values["merchant"]
    if values.get("category_id") is not None:
        row.category_id = category_service.get_usable(db, user, values["category_id"]).id
        row.category_source = "user"
    if values.get("status") == "skipped":
        row.status = "skipped"
    elif values.get("status") == "ready" or (
        row.status == "needs_review" and row.amount_paise is not None
    ):
        if row.amount_paise is None:
            raise Invalid("Add the amount first", code="amount_missing")
        row.kind = "debit"  # e.g. the user decides a "money in" row should be imported after all
        row.spent_on = row.spent_on or local_date(now, tz_of(user))
        row.status = "ready"
    db.commit()
    db.refresh(batch)
    return to_out(db, batch)


def confirm(db: Session, user: User, batch_id: uuid.UUID, now: datetime) -> ConfirmOut:
    """Create an expense for every 'ready' row and learn the shop → category choices. Running it
    again imports nothing twice."""
    batch = _own_batch(db, user, batch_id)
    tz = tz_of(user)
    source = ExpenseSource(batch.source)  # "sms", "csv" or "bill"
    other = None
    imported = 0
    for row in batch.rows:
        if row.status != "ready":
            continue
        if row.category_id is None:
            other = other or db.scalar(
                select(Category).where(Category.user_id.is_(None), Category.name == "Other")
            )
            row.category_id = other.id
        category_service.get_usable(db, user, row.category_id)
        expense = Expense(
            user_id=user.id,
            amount_paise=row.amount_paise,
            spent_at=local_noon_utc(row.spent_on, tz),
            time_known=False,
            category_id=row.category_id,
            merchant=row.merchant,
            merchant_raw=row.merchant_raw,
            kind=ExpenseKind.VARIABLE,
            source=source,
            tags=[],
        )
        db.add(expense)
        db.flush()
        row.expense_id = expense.id
        row.status = "imported"
        if row.category_source in ("user", "guess", "rule"):
            merchant_rules.learn(db, user, row.merchant, row.category_id)
        imported += 1
    batch.status = "confirmed"
    db.commit()
    db.refresh(batch)
    return ConfirmOut(imported=imported, batch=to_out(db, batch))


def discard(db: Session, user: User, batch_id: uuid.UUID) -> None:
    """Delete an import (its rows, not the expenses already created from it)."""
    db.delete(_own_batch(db, user, batch_id))
    db.commit()
