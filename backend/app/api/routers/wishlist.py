import uuid

from fastapi import APIRouter, Response, status

from app.api.deps import DB, CurrentUser, Now
from app.schemas.wishlist import BuyIn, WishlistCreate, WishlistItemOut, WishlistOut, WishlistPatch
from app.services import wishlist as service

router = APIRouter(prefix="/wishlist", tags=["wishlist"])


@router.get("", response_model=WishlistOut)
def list_wishlist(user: CurrentUser, db: DB, now: Now):
    """Every item with its cooling-off state, and for waiting items when the price fits
    (the Simulator's earliest-fit rule)."""
    return service.list_items(db, user, now)


@router.post("", response_model=WishlistItemOut, status_code=status.HTTP_201_CREATED)
def add(body: WishlistCreate, user: CurrentUser, db: DB, now: Now):
    """Add an item. It can be bought through the app after 48 hours."""
    return service.item_out(db, service.create(db, user, body, now), now)


@router.patch("/{item_id}", response_model=WishlistItemOut)
def edit(item_id: uuid.UUID, body: WishlistPatch, user: CurrentUser, db: DB, now: Now):
    return service.item_out(db, service.update(db, user, item_id, body), now)


@router.post("/{item_id}/buy", response_model=WishlistItemOut)
def buy(item_id: uuid.UUID, body: BuyIn, user: CurrentUser, db: DB, now: Now):
    """Record it as a one-off expense. 409 `still_cooling` before the 48 hours are up."""
    return service.item_out(db, service.buy(db, user, item_id, body, now), now)


@router.post("/{item_id}/drop", response_model=WishlistItemOut)
def drop(item_id: uuid.UUID, user: CurrentUser, db: DB, now: Now):
    """Decide not to buy it. Counted in "saved by waiting"."""
    return service.item_out(db, service.drop(db, user, item_id, now), now)


@router.post("/{item_id}/wait", response_model=WishlistItemOut)
def wait(item_id: uuid.UUID, user: CurrentUser, db: DB, now: Now):
    """ "Still thinking": wait another 24 hours."""
    return service.item_out(db, service.wait_longer(db, user, item_id, now), now)


@router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove(item_id: uuid.UUID, user: CurrentUser, db: DB):
    service.delete(db, user, item_id)
    return Response(status_code=204)
