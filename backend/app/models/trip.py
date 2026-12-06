"""Trip plan: trips with their own budget, their expenses, and the user's own expense kinds.

Kept apart from `expenses` on purpose: trip spending never counts toward the monthly budget.
"""

import uuid
from datetime import date, datetime

from sqlalchemy import BigInteger, CheckConstraint, Date, ForeignKey, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, TimestampMixin, UTCDateTime


class Trip(TimestampMixin, Base):
    __tablename__ = "trips"
    __table_args__ = (
        CheckConstraint("budget_paise > 0", name="budget_positive"),
        CheckConstraint("end_date >= start_date", name="dates_ordered"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(60))
    destination: Mapped[str | None] = mapped_column(String(60))
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)
    budget_paise: Mapped[int] = mapped_column(BigInteger)
    note: Mapped[str | None] = mapped_column(String(500))


class TripKind(TimestampMixin, Base):
    """A kind the user added (the nine built-in kinds live in app.domain.trips)."""

    __tablename__ = "trip_kinds"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(30))
    emoji: Mapped[str] = mapped_column(String(32))


class TripExpense(TimestampMixin, Base):
    __tablename__ = "trip_expenses"
    __table_args__ = (CheckConstraint("amount_paise > 0", name="amount_positive"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    trip_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("trips.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    amount_paise: Mapped[int] = mapped_column(BigInteger)
    day: Mapped[date] = mapped_column(Date)
    kind: Mapped[str] = mapped_column(String(10), default="other")  # a built-in key
    # When set, the custom kind wins over `kind`. Deleting the kind moves its expenses to
    # "other" in the service layer first.
    custom_kind_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("trip_kinds.id"))
    note: Mapped[str | None] = mapped_column(String(100))
    # Soft delete so a swipe-delete can be undone (decision D14).
    deleted_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
