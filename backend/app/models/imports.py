"""Phase 5A: SMS/CSV imports waiting for review, and the shop → category choices learnt from them.

Statuses are short strings (not database enums) so new ones can be added without a migration.
"""

import uuid
from datetime import date

from sqlalchemy import (
    BigInteger,
    Date,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base, TimestampMixin


class MerchantRule(TimestampMixin, Base):
    """A shop → category choice ("Swiggy is Food"), learnt when the user confirms one."""

    __tablename__ = "merchant_rules"
    __table_args__ = (UniqueConstraint("user_id", "pattern"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    pattern: Mapped[str] = mapped_column(String(100))  # categorize.merchant_key(shop)
    category_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("categories.id", ondelete="CASCADE"))
    hit_count: Mapped[int] = mapped_column(Integer, default=0)


class ImportBatch(TimestampMixin, Base):
    __tablename__ = "import_batches"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    source: Mapped[str] = mapped_column(String(10))  # sms | csv | bill
    filename: Mapped[str | None] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(12), default="open")  # open | confirmed

    rows: Mapped[list["ImportRow"]] = relationship(
        order_by="ImportRow.position", cascade="all, delete-orphan", lazy="selectin"
    )


class ImportRow(Base):
    __tablename__ = "import_rows"
    __table_args__ = (Index("ix_import_rows_user_id_dedupe_hash", "user_id", "dedupe_hash"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    batch_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("import_batches.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    position: Mapped[int] = mapped_column(Integer)
    raw_text: Mapped[str] = mapped_column(Text)
    kind: Mapped[str] = mapped_column(String(16))  # debit | credit | not_transaction
    reason: Mapped[str | None] = mapped_column(String(30))
    amount_paise: Mapped[int | None] = mapped_column(BigInteger)
    spent_on: Mapped[date | None] = mapped_column(Date)
    merchant: Mapped[str | None] = mapped_column(String(100))
    merchant_raw: Mapped[str | None] = mapped_column(String(200))
    account: Mapped[str | None] = mapped_column(String(8))
    reference: Mapped[str | None] = mapped_column(String(40))
    category_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("categories.id", ondelete="SET NULL")
    )
    category_source: Mapped[str] = mapped_column(String(8), default="none")  # rule|guess|none|user
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    dedupe_hash: Mapped[str | None] = mapped_column(String(64))
    # ready | needs_review | duplicate | skipped | imported
    status: Mapped[str] = mapped_column(String(16))
    duplicate_of_expense_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("expenses.id", ondelete="SET NULL")
    )
    expense_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("expenses.id", ondelete="SET NULL")
    )
