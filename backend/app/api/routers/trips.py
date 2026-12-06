import uuid

from fastapi import APIRouter, Response, status

from app.api.deps import DB, CurrentUser, Now
from app.schemas.trip import (
    TripCreate,
    TripDetailOut,
    TripExpenseCreate,
    TripExpenseOut,
    TripExpensePatch,
    TripKindCreate,
    TripKindOut,
    TripOut,
    TripPatch,
)
from app.services import trips as service

router = APIRouter(tags=["trips"])


@router.get("/trips", response_model=list[TripOut])
def list_trips(user: CurrentUser, db: DB):
    """Every trip with what's spent and left, newest start first. Trip money is separate:
    it never counts toward the monthly budget."""
    return service.list_trips(db, user)


@router.post("/trips", response_model=TripOut, status_code=status.HTTP_201_CREATED)
def create_trip(body: TripCreate, user: CurrentUser, db: DB):
    """422 `end_before_start` when the end date is before the start date."""
    return service.trip_out(db, service.create(db, user, body))


@router.get("/trips/{trip_id}", response_model=TripDetailOut)
def get_trip(trip_id: uuid.UUID, user: CurrentUser, db: DB):
    """The trip with totals by kind and its expenses grouped by day."""
    return service.detail(db, user, service.get_own(db, user, trip_id))


@router.patch("/trips/{trip_id}", response_model=TripOut)
def edit_trip(trip_id: uuid.UUID, body: TripPatch, user: CurrentUser, db: DB):
    return service.trip_out(db, service.update_trip(db, user, trip_id, body))


@router.delete("/trips/{trip_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_trip(trip_id: uuid.UUID, user: CurrentUser, db: DB):
    """Deletes the trip and all its expenses."""
    service.delete(db, user, trip_id)
    return Response(status_code=204)


@router.post(
    "/trips/{trip_id}/expenses",
    response_model=TripExpenseOut,
    status_code=status.HTTP_201_CREATED,
)
def add_expense(trip_id: uuid.UUID, body: TripExpenseCreate, user: CurrentUser, db: DB, now: Now):
    """422 `future_date` for a day after today; 422 `kind_unknown` for a kind that isn't yours."""
    return service.add_expense(db, user, trip_id, body, now)


@router.patch("/trips/{trip_id}/expenses/{expense_id}", response_model=TripExpenseOut)
def edit_expense(
    trip_id: uuid.UUID,
    expense_id: uuid.UUID,
    body: TripExpensePatch,
    user: CurrentUser,
    db: DB,
    now: Now,
):
    return service.update_expense(db, user, trip_id, expense_id, body, now)


@router.delete("/trips/{trip_id}/expenses/{expense_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_expense(trip_id: uuid.UUID, expense_id: uuid.UUID, user: CurrentUser, db: DB, now: Now):
    """Soft delete; `POST …/restore` undoes it."""
    service.delete_expense(db, user, trip_id, expense_id, now)
    return Response(status_code=204)


@router.post("/trips/{trip_id}/expenses/{expense_id}/restore", response_model=TripExpenseOut)
def restore_expense(trip_id: uuid.UUID, expense_id: uuid.UUID, user: CurrentUser, db: DB):
    return service.restore_expense(db, user, trip_id, expense_id)


@router.get("/trip-kinds", response_model=list[TripKindOut])
def list_kinds(user: CurrentUser, db: DB):
    """The nine built-in kinds, then the user's own."""
    return service.list_kinds(db, user)


@router.post("/trip-kinds", response_model=TripKindOut, status_code=status.HTTP_201_CREATED)
def add_kind(body: TripKindCreate, user: CurrentUser, db: DB):
    """409 `kind_exists` when the name is taken (case ignored), built-in names included."""
    return service.add_kind(db, user, body)


@router.delete("/trip-kinds/{kind_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_kind(kind_id: uuid.UUID, user: CurrentUser, db: DB):
    """Its expenses move to Other."""
    service.delete_kind(db, user, kind_id)
    return Response(status_code=204)
