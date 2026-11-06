"""Phase 5E: savings and investments the user puts money into (LIC, SIP, FD, stocks …).

Only money *put in* is recorded, plus an optional value the user types in themselves. The app
never fetches prices, links accounts or suggests products.
"""

import uuid
from datetime import date

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    SmallInteger,
    String,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base, TimestampMixin

PLAN_KINDS = ("sip", "mutual_fund", "stocks", "lic", "fd", "rd", "ppf", "nps", "gold", "other")


class SavingsPlan(TimestampMixin, Base):
    __tablename__ = "savings_plans"
    __table_args__ = (
        CheckConstraint("amount_paise IS NULL OR amount_paise > 0", name="amount_positive"),
        CheckConstraint("opening_paise >= 0", name="opening_non_negative"),
        CheckConstraint(
            "current_value_paise IS NULL OR current_value_paise >= 0", name="value_non_negative"
        ),
        CheckConstraint(
            "frequency IS NULL OR frequency IN ('monthly', 'yearly')", name="frequency"
        ),
        CheckConstraint("end_date IS NULL OR end_date >= start_date", name="date_order"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(100))
    kind: Mapped[str] = mapped_column(String(12))  # one of PLAN_KINDS
    provider: Mapped[str | None] = mapped_column(String(100))  # AMC, insurer, bank, broker
    # Regular contribution (SIP, RD instalment, LIC premium); all null for one-off holdings.
    amount_paise: Mapped[int | None] = mapped_column(BigInteger)
    frequency: Mapped[str | None] = mapped_column(String(10))  # monthly | yearly
    due_day: Mapped[int | None] = mapped_column(SmallInteger)
    due_month: Mapped[int | None] = mapped_column(SmallInteger)
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)  # maturity / last instalment
    # Put in before the user started tracking here.
    opening_paise: Mapped[int] = mapped_column(BigInteger, default=0, server_default=text("0"))
    current_value_paise: Mapped[int | None] = mapped_column(BigInteger)  # typed by the user
    value_as_of: Mapped[date | None] = mapped_column(Date)
    cover_paise: Mapped[int | None] = mapped_column(BigInteger)  # LIC / ULIP life cover
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    entries: Mapped[list["SavingsEntry"]] = relationship(
        order_by="SavingsEntry.saved_on.desc()", cascade="all, delete-orphan", lazy="selectin"
    )


class SavingsEntry(TimestampMixin, Base):
    """Money put into a plan on a day. `occurrence_date` links it to a regular due date."""

    __tablename__ = "savings_entries"
    __table_args__ = (
        CheckConstraint("amount_paise > 0", name="amount_positive"),
        Index(
            "uq_savings_entries_occurrence",
            "plan_id",
            "occurrence_date",
            unique=True,
            sqlite_where=text("occurrence_date IS NOT NULL"),
            postgresql_where=text("occurrence_date IS NOT NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    plan_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("savings_plans.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    amount_paise: Mapped[int] = mapped_column(BigInteger)
    saved_on: Mapped[date] = mapped_column(Date)
    occurrence_date: Mapped[date | None] = mapped_column(Date)
    note: Mapped[str | None] = mapped_column(String(200))
