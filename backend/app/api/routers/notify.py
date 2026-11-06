"""Phase 5D: the morning summary and push-device registration."""

from typing import Literal

from fastapi import APIRouter, Response, status

from app.api.deps import DB, CurrentUser, Now, Rephraser
from app.schemas.notify import DeviceIn, DeviceOut, MorningSummaryOut
from app.services import morning, push

router = APIRouter(tags=["notifications"])


@router.get("/summary/morning", response_model=MorningSummaryOut)
def morning_summary(
    user: CurrentUser,
    db: DB,
    now: Now,
    rephraser: Rephraser,
    day: Literal["today", "tomorrow"] = "today",
    wording: Literal["template", "friendly"] = "template",
):
    """What the morning notification says: that day's safe-to-spend, bills due and wishlist
    items ready. The phone schedules it locally, so the amount never goes through a push
    service."""
    return morning.summary(db, user, now, day, rephraser if wording == "friendly" else None)


@router.get("/features", tags=["meta"])
def features(rephraser: Rephraser) -> dict[str, bool]:
    """Optional server features the app can offer (no login needed)."""
    return {"ai_rephrase": rephraser is not None}


@router.post("/devices", response_model=DeviceOut)
def register_device(body: DeviceIn, user: CurrentUser, db: DB):
    """Register (or update) this phone's push token. Installed builds only."""
    return push.register(db, user, body)


@router.delete("/devices/{token}", status_code=status.HTTP_204_NO_CONTENT)
def unregister_device(token: str, user: CurrentUser, db: DB):
    push.unregister(db, user, token)
    return Response(status_code=204)
