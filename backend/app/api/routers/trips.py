import uuid

from fastapi import APIRouter, Response, status

from app.api.deps import DB, CurrentUser
from app.schemas.trip import TripCreate, TripDetailOut, TripOut, TripPatch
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
    return service.trip_out(db, service.update(db, user, trip_id, body))


@router.delete("/trips/{trip_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_trip(trip_id: uuid.UUID, user: CurrentUser, db: DB):
    """Deletes the trip and all its expenses."""
    service.delete(db, user, trip_id)
    return Response(status_code=204)
