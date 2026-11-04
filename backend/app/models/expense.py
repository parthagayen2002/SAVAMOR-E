import uuid
from datetime import date, datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Column,
    Date,
    ForeignKey,
    Index,
    String,
    Table,
    UniqueConstraint,
    Uuid,
    false,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base, TimestampMixin, UTCDateTime
from app.models.category import Category
from app.models.enums import ExpenseKind, ExpenseSource, str_enum

expense_tags = Table(
    "expense_tags",
    Base.metadata,
    Column("expense_id", ForeignKey("expenses.id", ondelete="CASCADE"), primary_key=True),
    Column("tag_id", ForeignKey("tags.id", ondelete="CASCADE"), primary_key=True),
)


class Tag(TimestampMixin, Base):
    __tablename__ = "tags"
    __table_args__ = (UniqueConstraint("user_id", "name"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(30))  # stored lowercased


class Expense(TimestampMixin, Base):
    __tablename__ = "expenses"
    __table_args__ = (
        CheckConstraint("amount_paise > 0", name="amount_positive"),
        # A recurring link always names the occurrence it pays, and vice versa.
        CheckConstraint(
            "(recurring_expense_id IS NULL) = (occurrence_date IS NULL)",
            name="recurring_link_complete",
        ),
        Index("ix_expenses_user_id_spent_at", "user_id", "spent_at"),
        # A bill occurrence can be paid once; soft-deleting the payment frees it again.
        Index(
            "uq_expenses_recurring_occurrence",
            "recurring_expense_id",
            "occurrence_date",
            unique=True,
            sqlite_where=text("deleted_at IS NULL"),
            postgresql_where=text("deleted_at IS NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    amount_paise: Mapped[int] = mapped_column(BigInteger)
    spent_at: Mapped[datetime] = mapped_column(UTCDateTime)
    time_known: Mapped[bool] = mapped_column(Boolean, default=True)
    category_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("categories.id"), index=True)
    merchant: Mapped[str | None] = mapped_column(String(100))
    merchant_raw: Mapped[str | None] = mapped_column(String(200))
    note: Mapped[str | None] = mapped_column(String(500))
    kind: Mapped[ExpenseKind] = mapped_column(
        str_enum(ExpenseKind, "expense_kind"), default=ExpenseKind.VARIABLE
    )
    source: Mapped[ExpenseSource] = mapped_column(
        str_enum(ExpenseSource, "expense_source"), default=ExpenseSource.MANUAL
    )
    # No ON DELETE SET NULL: that would break `recurring_link_complete`. Deleting a bill rule
    # unlinks its expenses in the service layer (both columns at once).
    recurring_expense_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("recurring_expenses.id")
    )
    occurrence_date: Mapped[date | None] = mapped_column(Date)
    deleted_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    # Generated demo data (Phase 2). Always labelled in the UI; wiped by DELETE /demo/data.
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())

    category: Mapped[Category] = relationship(lazy="joined")
    tags: Mapped[list[Tag]] = relationship(secondary=expense_tags, lazy="selectin")
