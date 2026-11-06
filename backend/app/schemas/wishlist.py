import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.common import Name, OptionalText, OutModel, Paise
from app.schemas.forecast import DISCLAIMER


class WishlistCreate(BaseModel):
    name: Name
    price_paise: Paise
    category_id: uuid.UUID | None = None
    note: OptionalText(500) = None
    origin: Literal["manual", "simulator"] = "manual"


class WishlistPatch(BaseModel):
    name: Name | None = None
    price_paise: Paise | None = None
    category_id: uuid.UUID | None = None
    note: OptionalText(500) = None


class BuyIn(BaseModel):
    spent_on: date | None = Field(default=None, description="Default today")
    category_id: uuid.UUID | None = Field(
        default=None, description="Default: the item's category, else Other"
    )


class ItemFit(OutModel):
    """When the price fits, by the same rule as the Simulator's "earliest date it fits"."""

    status: Literal["fits_now", "fits_later", "not_within_horizon", "already_short", "no_plan"]
    date: date | None
    basis: Literal["savings", "budget"] | None
    message: str


class WishlistItemOut(OutModel):
    id: uuid.UUID
    name: str
    price_paise: int
    category_id: uuid.UUID | None
    category_name: str | None
    note: str | None
    origin: str
    state: Literal["cooling", "ready", "bought", "dropped"]
    hours_left: int | None = Field(description="Whole hours left, rounded up; only while cooling")
    created_at: datetime
    cooling_until: datetime
    decided_at: datetime | None
    expense_id: uuid.UUID | None
    fit: ItemFit | None = Field(description="Only for items still waiting (cooling or ready)")


class WishlistSummary(OutModel):
    cooling: int
    ready: int
    bought: int
    dropped: int
    dropped_paise: int = Field(
        description='Total price of items the user decided not to buy ("saved by waiting")'
    )
    bought_paise: int


class WishlistOut(OutModel):
    items: list[WishlistItemOut] = Field(
        description="Ready first, then cooling (soonest first), then decided (newest first)"
    )
    summary: WishlistSummary
    cooling_hours: int
    disclaimer: str = DISCLAIMER
