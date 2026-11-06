"""Phase 5E: EMIs and insurance at a glance, and savings & investments tracking."""

import uuid

from fastapi import APIRouter, Response, status

from app.api.deps import DB, CurrentUser, Now
from app.schemas.commitments import (
    CommitmentsOut,
    EntryIn,
    EntryOut,
    SavingsOverviewOut,
    SavingsPlanCreate,
    SavingsPlanOut,
    SavingsPlanPatch,
)
from app.services import commitments, savings_plans

router = APIRouter(tags=["commitments"])


@router.get("/commitments", response_model=CommitmentsOut)
def overview(user: CurrentUser, db: DB, now: Now):
    """EMIs (left to pay, last EMI) and insurance (cover, next renewal). Add or edit them as
    bills with `bill_type` emi / insurance."""
    return commitments.overview(db, user, now)


@router.get("/savings-plans", response_model=SavingsOverviewOut)
def list_plans(user: CurrentUser, db: DB, now: Now):
    """Every plan with money put in (this cycle, this financial year, in total), this cycle's
    regular due dates and the value you typed, if any."""
    return savings_plans.overview(db, user, now)


@router.post("/savings-plans", response_model=SavingsPlanOut, status_code=status.HTTP_201_CREATED)
def create_plan(body: SavingsPlanCreate, user: CurrentUser, db: DB, now: Now):
    plan = savings_plans.create(db, user, body, now)
    return savings_plans.get(db, user, plan.id, now)


@router.get("/savings-plans/{plan_id}", response_model=SavingsPlanOut)
def get_plan(plan_id: uuid.UUID, user: CurrentUser, db: DB, now: Now):
    return savings_plans.get(db, user, plan_id, now)


@router.patch("/savings-plans/{plan_id}", response_model=SavingsPlanOut)
def update_plan(plan_id: uuid.UUID, body: SavingsPlanPatch, user: CurrentUser, db: DB, now: Now):
    savings_plans.update(db, user, plan_id, body, now)
    return savings_plans.get(db, user, plan_id, now)


@router.delete("/savings-plans/{plan_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_plan(plan_id: uuid.UUID, user: CurrentUser, db: DB):
    savings_plans.delete(db, user, plan_id)
    return Response(status_code=204)


@router.post(
    "/savings-plans/{plan_id}/entries",
    response_model=EntryOut,
    status_code=status.HTTP_201_CREATED,
)
def add_entry(plan_id: uuid.UUID, body: EntryIn, user: CurrentUser, db: DB, now: Now):
    """Record money put in. With `occurrence_date`, ticks off that regular due date (once)."""
    return savings_plans.add_entry(db, user, plan_id, body, now)


@router.delete(
    "/savings-plans/{plan_id}/entries/{entry_id}", status_code=status.HTTP_204_NO_CONTENT
)
def delete_entry(plan_id: uuid.UUID, entry_id: uuid.UUID, user: CurrentUser, db: DB):
    savings_plans.delete_entry(db, user, plan_id, entry_id)
    return Response(status_code=204)
