import uuid

from fastapi import APIRouter, Response, status

from app.api.deps import DB, CurrentUser, Now
from app.domain.cycle import cycle_for, local_date
from app.schemas.finance import (
    BudgetPlanIn,
    BudgetPlanOut,
    CycleSummary,
    IncomeCreate,
    IncomeOut,
    IncomePatch,
    SavingsGoalCreate,
    SavingsGoalOut,
    SavingsGoalPatch,
)
from app.services import cycles, finance
from app.services.expenses import tz_of

router = APIRouter()

# ---------- income ----------


@router.get("/income-sources", response_model=list[IncomeOut], tags=["income"])
def list_income(user: CurrentUser, db: DB):
    return finance.list_income(db, user)


@router.post(
    "/income-sources",
    response_model=IncomeOut,
    status_code=status.HTTP_201_CREATED,
    tags=["income"],
)
def create_income(body: IncomeCreate, user: CurrentUser, db: DB):
    return finance.create_income(db, user, body)


@router.patch("/income-sources/{income_id}", response_model=IncomeOut, tags=["income"])
def update_income(income_id: uuid.UUID, body: IncomePatch, user: CurrentUser, db: DB):
    return finance.update_income(db, user, income_id, body)


@router.delete(
    "/income-sources/{income_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["income"]
)
def delete_income(income_id: uuid.UUID, user: CurrentUser, db: DB):
    finance.delete_income(db, user, income_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------- budget ----------


@router.get("/budget-plans/current", response_model=BudgetPlanOut | None, tags=["budget"])
def current_budget(user: CurrentUser, db: DB, now: Now):
    """The plan in force for the current cycle, or null if no budget has been set."""
    cycle = cycle_for(local_date(now, tz_of(user)), user.cycle_start_day)
    plan = finance.plan_for_cycle(db, user, cycle)
    return finance.plan_out(plan) if plan else None


@router.put("/budget-plans", response_model=BudgetPlanOut, tags=["budget"])
def put_budget(body: BudgetPlanIn, user: CurrentUser, db: DB, now: Now):
    plan = finance.upsert_plan(db, user, body, local_date(now, tz_of(user)))
    return finance.plan_out(plan)


# ---------- savings goals ----------


@router.get("/savings-goals", response_model=list[SavingsGoalOut], tags=["savings"])
def list_goals(user: CurrentUser, db: DB):
    return finance.list_goals(db, user)


@router.post(
    "/savings-goals",
    response_model=SavingsGoalOut,
    status_code=status.HTTP_201_CREATED,
    tags=["savings"],
)
def create_goal(body: SavingsGoalCreate, user: CurrentUser, db: DB):
    return finance.create_goal(db, user, body)


@router.patch("/savings-goals/{goal_id}", response_model=SavingsGoalOut, tags=["savings"])
def update_goal(goal_id: uuid.UUID, body: SavingsGoalPatch, user: CurrentUser, db: DB):
    return finance.update_goal(db, user, goal_id, body)


@router.delete("/savings-goals/{goal_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["savings"])
def delete_goal(goal_id: uuid.UUID, user: CurrentUser, db: DB):
    finance.delete_goal(db, user, goal_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------- cycle ----------


@router.get("/cycles/current", response_model=CycleSummary, tags=["cycle"])
def current_cycle(user: CurrentUser, db: DB, now: Now):
    return cycles.current_summary(db, user, now)
