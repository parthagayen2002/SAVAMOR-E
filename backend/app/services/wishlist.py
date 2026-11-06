"""Wishlist with a 48-hour cooling-off (Phase 5B).

Each waiting item also says when its price fits, using the Simulator's own rule
(`earliest_fit`), so the wishlist and "Can I afford it?" never disagree. The forecast is built
once per request and shared by every item.
"""

import uuid
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.domain import wishlist as rules
from app.domain.cycle import local_date
from app.domain.enums import ExpenseKind, ExpenseSource
from app.domain.simulator import earliest_fit
from app.errors import Conflict, NotFound
from app.models import Category, User, WishlistItem
from app.models.category import system_category_id
from app.schemas.expense import ExpenseCreate
from app.schemas.wishlist import (
    BuyIn,
    ItemFit,
    WishlistCreate,
    WishlistItemOut,
    WishlistOut,
    WishlistPatch,
    WishlistSummary,
)
from app.services import categories
from app.services.expenses import _build, tz_of
from app.services.forecasting import outlook
from app.services.simulator import _fit_message, _horizon  # same rule and wording

MAX_WAITING = 100

_ORDER = {"ready": 0, "cooling": 1, "bought": 2, "dropped": 2}


def _get_own(db: Session, user: User, item_id: uuid.UUID) -> WishlistItem:
    item = db.get(WishlistItem, item_id)
    if item is None or item.user_id != user.id:
        raise NotFound("Wishlist item not found")
    return item


def _require_waiting(item: WishlistItem) -> None:
    if item.status != rules.WAITING:
        raise Conflict(f"This item is already {item.status}.", code=f"already_{item.status}")


def _names(db: Session, ids: set[uuid.UUID]) -> dict[uuid.UUID, str]:
    if not ids:
        return {}
    return dict(db.execute(select(Category.id, Category.name).where(Category.id.in_(ids))).all())


def _out(
    item: WishlistItem, now: datetime, names: dict[uuid.UUID, str], fit: ItemFit | None = None
) -> WishlistItemOut:
    s = rules.state_of(item.status, item.cooling_until, now)
    return WishlistItemOut(
        id=item.id,
        name=item.name,
        price_paise=item.price_paise,
        category_id=item.category_id,
        category_name=names.get(item.category_id) if item.category_id else None,
        note=item.note,
        origin=item.origin,
        state=s.state,
        hours_left=s.hours_left,
        created_at=item.created_at,
        cooling_until=item.cooling_until,
        decided_at=item.decided_at,
        expense_id=item.expense_id,
        fit=fit,
    )


def item_out(db: Session, item: WishlistItem, now: datetime) -> WishlistItemOut:
    return _out(item, now, _names(db, {item.category_id} if item.category_id else set()))


def _fits(db: Session, user: User, now: datetime, prices: set[int]) -> dict[int, ItemFit]:
    """Earliest-fit answer per distinct price, from one shared forecast."""
    if not prices:
        return {}
    o = outlook(db, user, now)
    plans, _ = _horizon(db, user, o)
    out = {}
    for price in prices:
        fit = earliest_fit(plans, o.facts.today, price, o.facts.contributions_paise)
        out[price] = ItemFit(
            status=fit.status, date=fit.date, basis=fit.basis, message=_fit_message(fit, price)
        )
    return out


def list_items(db: Session, user: User, now: datetime) -> WishlistOut:
    items = list(db.scalars(select(WishlistItem).where(WishlistItem.user_id == user.id)))
    names = _names(db, {i.category_id for i in items if i.category_id})
    waiting = [i for i in items if i.status == rules.WAITING]
    fits = _fits(db, user, now, {i.price_paise for i in waiting})
    out = [
        _out(i, now, names, fits.get(i.price_paise) if i.status == rules.WAITING else None)
        for i in items
    ]

    def key(o: WishlistItemOut):
        if o.state in ("ready", "cooling"):
            return (_ORDER[o.state], o.cooling_until.timestamp())
        return (_ORDER[o.state], -(o.decided_at or o.created_at).timestamp())

    out.sort(key=key)
    count = {s: sum(o.state == s for o in out) for s in ("cooling", "ready", "bought", "dropped")}
    return WishlistOut(
        items=out,
        summary=WishlistSummary(
            **count,
            dropped_paise=sum(o.price_paise for o in out if o.state == "dropped"),
            bought_paise=sum(o.price_paise for o in out if o.state == "bought"),
        ),
        cooling_hours=rules.COOLING_HOURS,
    )


def create(db: Session, user: User, data: WishlistCreate, now: datetime) -> WishlistItem:
    if data.category_id is not None:
        categories.get_usable(db, user, data.category_id)
    waiting = db.scalar(
        select(func.count())
        .select_from(WishlistItem)
        .where(WishlistItem.user_id == user.id, WishlistItem.status == rules.WAITING)
    )
    if waiting >= MAX_WAITING:
        raise Conflict(
            f"Your wishlist already has {MAX_WAITING} items waiting. Decide on some first.",
            code="wishlist_full",
        )
    item = WishlistItem(
        user_id=user.id,
        name=data.name,
        price_paise=data.price_paise,
        category_id=data.category_id,
        note=data.note,
        origin=data.origin,
        cooling_until=rules.cooling_until(now),
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def update(db: Session, user: User, item_id: uuid.UUID, data: WishlistPatch) -> WishlistItem:
    item = _get_own(db, user, item_id)
    _require_waiting(item)
    fields = data.model_dump(exclude_unset=True)
    if fields.get("category_id") is not None:
        categories.get_usable(db, user, fields["category_id"])
    for key in ("name", "price_paise"):  # required on the item: null means "leave as is"
        if key in fields and fields[key] is None:
            del fields[key]
    for key, value in fields.items():
        setattr(item, key, value)
    db.commit()
    db.refresh(item)
    return item


def buy(db: Session, user: User, item_id: uuid.UUID, data: BuyIn, now: datetime) -> WishlistItem:
    """Record the purchase as a one-off expense. Refused while the item is still cooling off."""
    item = _get_own(db, user, item_id)
    _require_waiting(item)
    state = rules.state_of(item.status, item.cooling_until, now)
    if state.state == "cooling":
        raise Conflict(
            f"Still cooling off: {state.hours_left} h left. Wait it out, or drop it.",
            code="still_cooling",
            data={"cooling_until": item.cooling_until.isoformat(), "hours_left": state.hours_left},
        )
    category_id = data.category_id or item.category_id or system_category_id("Other")
    expense = _build(
        db,
        user,
        ExpenseCreate(
            amount_paise=item.price_paise,
            category_id=category_id,
            note=item.name,
            spent_on=data.spent_on or local_date(now, tz_of(user)),
            kind=ExpenseKind.ONE_OFF,  # a planned one-off: kept out of the daily forecast
        ),
        now,
        source=ExpenseSource.MANUAL,
    )
    db.flush()
    item.status, item.decided_at, item.expense_id = rules.BOUGHT, now, expense.id
    item.category_id = category_id
    db.commit()
    db.refresh(item)
    return item


def drop(db: Session, user: User, item_id: uuid.UUID, now: datetime) -> WishlistItem:
    """Decide not to buy it (allowed any time, also while cooling)."""
    item = _get_own(db, user, item_id)
    _require_waiting(item)
    item.status, item.decided_at = rules.DROPPED, now
    db.commit()
    db.refresh(item)
    return item


def wait_longer(db: Session, user: User, item_id: uuid.UUID, now: datetime) -> WishlistItem:
    """ "Still thinking": another 24 hours from now."""
    item = _get_own(db, user, item_id)
    _require_waiting(item)
    item.cooling_until = rules.wait_longer(item.cooling_until, now)
    db.commit()
    db.refresh(item)
    return item


def delete(db: Session, user: User, item_id: uuid.UUID) -> None:
    """Remove the item from the list. A recorded purchase stays in expenses."""
    db.delete(_get_own(db, user, item_id))
    db.commit()
