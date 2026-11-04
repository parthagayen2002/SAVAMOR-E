import uuid
from datetime import date

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    UniqueConstraint,
    Uuid,
    false,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base, TimestampMixin


class BudgetPlan(TimestampMixin, Base):
    """A versioned SPENDING budget (decision D1). Savings goals live in their own table.

    The plan in force for a cycle is the one with the latest `effective_from <= cycle.start`,
    so changing the budget never rewrites past cycles.
    """

    __tablename__ = "budget_plans"
    __table_args__ = (
        UniqueConstraint("user_id", "effective_from"),
        CheckConstraint("budget_paise > 0", name="budget_positive"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    effective_from: Mapped[date] = mapped_column(Date)
    budget_paise: Mapped[int] = mapped_column(BigInteger)
    # Generated demo data (Phase 2). Always labelled in the UI; wiped by DELETE /demo/data.
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())

    category_limits: Mapped[list["CategoryBudget"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin", passive_deletes=True
    )


class CategoryBudget(Base):
    __tablename__ = "category_budgets"
    __table_args__ = (CheckConstraint("limit_paise > 0", name="limit_positive"),)

    budget_plan_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("budget_plans.id", ondelete="CASCADE"), primary_key=True
    )
    category_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("categories.id"), primary_key=True)
    limit_paise: Mapped[int] = mapped_column(BigInteger)
