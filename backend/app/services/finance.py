"""Income sources, budget plans and savings goals."""

import uuid
from datetime import date

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.cycle import Cycle, cycle_for
from app.domain.recurrence import Schedule, occurrences
from app.errors import Invalid, NotFound
from app.models import BudgetPlan, CategoryBudget, IncomeSource, SavingsGoal, User
from app.schemas.common import Warning
from app.schemas.finance import (
    BudgetPlanIn,
    BudgetPlanOut,
    CategoryLimit,
    IncomeCreate,
    IncomeOut,
    IncomePatch,
    SavingsGoalCreate,
    SavingsGoalPatch,
)
from app.services import categories as category_service
from app.services import savings_plans
from app.services.common import patch_values

# ---------- income ----------


def _get_income(db: Session, user: User, income_id: uuid.UUID) -> IncomeSource:
    income = db.get(IncomeSource, income_id)
    if income is None or income.user_id != user.id:
        raise NotFound("Income source not found")
    return income


def list_income(db: Session, user: User) -> list[IncomeSource]:
    return list(
        db.scalars(
            select(IncomeSource).where(IncomeSource.user_id == user.id).order_by(IncomeSource.name)
        )
    )


def create_income(db: Session, user: User, data: IncomeCreate) -> IncomeSource:
    income = IncomeSource(user_id=user.id, **data.model_dump())
    db.add(income)
    db.commit()
    return income


def update_income(db: Session, user: User, income_id: uuid.UUID, patch: IncomePatch):
    income = _get_income(db, user, income_id)
    values = patch_values(patch, nullable={"pay_day", "anchor_date"})
    merged = IncomeOut.model_validate(income).model_dump() | values
    try:
        validated = IncomeCreate.model_validate(merged)
    except ValidationError as exc:
        raise Invalid(exc.errors()[0]["msg"].removeprefix("Value error, ")) from exc
    for key in values:
        setattr(income, key, getattr(validated, key))
    db.commit()
    return income


def delete_income(db: Session, user: User, income_id: uuid.UUID) -> None:
    db.delete(_get_income(db, user, income_id))
    db.commit()


def expected_income(db: Session, user: User, start: date, end: date) -> int | None:
    """Sum of income occurrences in [start, end]; None when the user has no active income."""
    sources = [s for s in list_income(db, user) if s.is_active]
    if not sources:
        return None
    total = 0
    for s in sources:
        schedule = Schedule(frequency=s.frequency, day=s.pay_day, anchor=s.anchor_date)
        total += s.amount_paise * len(occurrences(schedule, start, end))
    return total


# ---------- budget plans ----------


def plan_for_cycle(db: Session, user: User, cycle: Cycle) -> BudgetPlan | None:
    return db.scalar(
        select(BudgetPlan)
        .where(BudgetPlan.user_id == user.id, BudgetPlan.effective_from <= cycle.start)
        .order_by(BudgetPlan.effective_from.desc())
        .limit(1)
    )


def plan_out(plan: BudgetPlan) -> BudgetPlanOut:
    limits = [CategoryLimit.model_validate(cl) for cl in plan.category_limits]
    warnings = []
    total_limits = sum(cl.limit_paise for cl in limits)
    if total_limits > plan.budget_paise:
        warnings.append(
            Warning(
                code="category_limits_exceed_budget",
                message="Your category limits add up to more than your monthly budget.",
                data={"limits_total_paise": total_limits, "budget_paise": plan.budget_paise},
            )
        )
    return BudgetPlanOut(
        id=plan.id,
        effective_from=plan.effective_from,
        budget_paise=plan.budget_paise,
        category_limits=sorted(limits, key=lambda cl: str(cl.category_id)),
        is_synthetic=plan.is_synthetic,
        warnings=warnings,
    )


def upsert_plan(db: Session, user: User, data: BudgetPlanIn, today: date) -> BudgetPlan:
    current = cycle_for(today, user.cycle_start_day)
    effective_from = data.effective_from or current.start
    if cycle_for(effective_from, user.cycle_start_day).start != effective_from:
        raise Invalid(
            "effective_from must be the first day of a budget cycle",
            code="not_cycle_start",
            data={"current_cycle_start": current.start.isoformat()},
        )
    if effective_from < current.start:
        raise Invalid("Past cycles can't be re-budgeted", code="past_cycle")

    seen: set[uuid.UUID] = set()
    for cl in data.category_limits:
        if cl.category_id in seen:
            raise Invalid("Each category can have only one limit", code="duplicate_category")
        seen.add(cl.category_id)
        category_service.get_usable(db, user, cl.category_id)

    plan = db.scalar(
        select(BudgetPlan).where(
            BudgetPlan.user_id == user.id, BudgetPlan.effective_from == effective_from
        )
    )
    if plan is None:
        plan = BudgetPlan(user_id=user.id, effective_from=effective_from)
        db.add(plan)
    plan.budget_paise = data.budget_paise
    plan.category_limits.clear()
    db.flush()  # delete old limits before inserting rows with the same primary keys
    plan.category_limits.extend(
        CategoryBudget(category_id=cl.category_id, limit_paise=cl.limit_paise)
        for cl in data.category_limits
    )
    db.commit()
    db.refresh(plan)
    return plan


# ---------- savings goals ----------


def _get_goal(db: Session, user: User, goal_id: uuid.UUID) -> SavingsGoal:
    goal = db.get(SavingsGoal, goal_id)
    if goal is None or goal.user_id != user.id:
        raise NotFound("Savings goal not found")
    return goal


def list_goals(db: Session, user: User) -> list[SavingsGoal]:
    return list(
        db.scalars(
            select(SavingsGoal)
            .where(SavingsGoal.user_id == user.id)
            .order_by(SavingsGoal.is_active.desc(), SavingsGoal.created_at)
        )
    )


def create_goal(db: Session, user: User, data: SavingsGoalCreate) -> SavingsGoal:
    goal = SavingsGoal(user_id=user.id, **data.model_dump())
    db.add(goal)
    db.commit()
    return goal


def update_goal(db: Session, user: User, goal_id: uuid.UUID, patch: SavingsGoalPatch):
    goal = _get_goal(db, user, goal_id)
    for key, value in patch_values(patch, nullable={"target_date"}).items():
        setattr(goal, key, value)
    db.commit()
    return goal


def delete_goal(db: Session, user: User, goal_id: uuid.UUID) -> None:
    db.delete(_get_goal(db, user, goal_id))
    db.commit()


def monthly_contributions(db: Session, user: User) -> int:
    """Savings goals' monthly amounts plus regular contributions to savings plans (SIP, RD,
    LIC premium as a monthly equivalent). Income minus the budget should cover this (D1)."""
    goals = sum(g.monthly_contribution_paise for g in list_goals(db, user) if g.is_active)
    return goals + savings_plans.monthly_total(db, user)
