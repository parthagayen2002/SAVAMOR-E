import uuid
from datetime import date

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    SmallInteger,
    String,
    Uuid,
    false,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, TimestampMixin
from app.models.enums import Frequency, str_enum


class RecurringExpense(TimestampMixin, Base):
    """A committed bill: rent, subscription, fee. Occurrences are computed, not stored."""

    __tablename__ = "recurring_expenses"
    __table_args__ = (
        CheckConstraint("amount_paise > 0", name="amount_positive"),
        CheckConstraint("due_day BETWEEN 1 AND 31", name="due_day"),
        CheckConstraint("due_month IS NULL OR due_month BETWEEN 1 AND 12", name="due_month"),
        CheckConstraint("end_date IS NULL OR end_date >= start_date", name="date_order"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(100))
    amount_paise: Mapped[int] = mapped_column(BigInteger)
    category_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("categories.id"))
    merchant: Mapped[str | None] = mapped_column(String(100))
    frequency: Mapped[Frequency] = mapped_column(
        str_enum(Frequency, "recurring_frequency"), default=Frequency.MONTHLY
    )
    # monthly/yearly: day of month (clamped to month length); weekly: ISO weekday 1..7
    due_day: Mapped[int] = mapped_column(SmallInteger)
    due_month: Mapped[int | None] = mapped_column(SmallInteger)  # yearly only
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    # Generated demo data (Phase 2). Always labelled in the UI; wiped by DELETE /demo/data.
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    # Phase 5E: what kind of commitment this is. EMIs and premiums are bills with extra details.
    # bill | emi | insurance, validated by the API (no CHECK: adding one would rebuild the table).
    bill_type: Mapped[str] = mapped_column(String(10), default="bill", server_default="bill")
    provider: Mapped[str | None] = mapped_column(String(100))  # lender or insurer
    cover_paise: Mapped[int | None] = mapped_column(BigInteger)  # insurance: sum insured
    loan_amount_paise: Mapped[int | None] = mapped_column(BigInteger)  # EMI: amount borrowed
    emi_total: Mapped[int | None] = mapped_column(SmallInteger)  # EMI: instalments in the loan
