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


class IncomeSource(TimestampMixin, Base):
    __tablename__ = "income_sources"
    __table_args__ = (
        CheckConstraint("amount_paise > 0", name="amount_positive"),
        CheckConstraint("pay_day IS NULL OR pay_day BETWEEN 1 AND 31", name="pay_day"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(100))
    amount_paise: Mapped[int] = mapped_column(BigInteger)
    frequency: Mapped[Frequency] = mapped_column(
        str_enum(Frequency, "income_frequency"), default=Frequency.MONTHLY
    )
    # monthly: day of month (clamped); weekly: ISO weekday 1..7; biweekly/one_time: unused
    pay_day: Mapped[int | None] = mapped_column(SmallInteger)
    anchor_date: Mapped[date | None] = mapped_column(Date)  # biweekly reference / one_time date
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    # Generated demo data (Phase 2). Always labelled in the UI; wiped by DELETE /demo/data.
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
