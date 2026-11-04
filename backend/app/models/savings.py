import uuid
from datetime import date

from sqlalchemy import BigInteger, Boolean, CheckConstraint, Date, ForeignKey, String, Uuid, false
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, TimestampMixin


class SavingsGoal(TimestampMixin, Base):
    __tablename__ = "savings_goals"
    __table_args__ = (
        CheckConstraint("target_paise > 0", name="target_positive"),
        CheckConstraint("monthly_contribution_paise >= 0", name="contribution_non_negative"),
        CheckConstraint("saved_paise >= 0", name="saved_non_negative"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(100))
    target_paise: Mapped[int] = mapped_column(BigInteger)
    # Amount the user intends to set aside each budget cycle; drives the D1 savings warning.
    monthly_contribution_paise: Mapped[int] = mapped_column(BigInteger, default=0)
    saved_paise: Mapped[int] = mapped_column(BigInteger, default=0)
    target_date: Mapped[date | None] = mapped_column(Date)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    # Generated demo data (Phase 2). Always labelled in the UI; wiped by DELETE /demo/data.
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
