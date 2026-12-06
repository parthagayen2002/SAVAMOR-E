from dataclasses import asdict
from typing import Literal

from fastapi import APIRouter, status
from pydantic import BaseModel, Field

from app.api.deps import DB, CurrentUser, Now
from app.domain.synthetic.profiles import PROFILES
from app.schemas.common import OutModel, Paise
from app.services import demo

router = APIRouter(prefix="/demo", tags=["demo"])


class ProfileOut(OutModel):
    key: str
    label: str
    description: str


class SeedIn(BaseModel):
    profile: Literal["student", "young_professional"]
    months: int = Field(default=4, ge=3, le=6, description="Full cycles of history before today")
    seed: int = Field(default=42, ge=0, le=2**31 - 1, description="Same seed → same data")
    budget_paise: Paise | None = Field(
        default=None,
        description="Monthly spending budget the user chose. Replaces the profile's own; "
        "its category limits are resized to fit. Omit to keep the profile's budget.",
    )


class SeedOut(OutModel):
    profile: str
    seed: int
    start: str
    end: str
    payday_rule: str
    expenses: int
    bills: int
    income_sources: int
    savings_goals: int


class WipeOut(OutModel):
    expenses: int
    bills: int
    income_sources: int
    savings_goals: int
    budget_plans: int


@router.get("/profiles", response_model=list[ProfileOut])
def list_profiles():
    return [
        ProfileOut(key=p.key, label=p.label, description=p.description) for p in PROFILES.values()
    ]


@router.post("/seed", response_model=SeedOut, status_code=status.HTTP_201_CREATED)
def seed_demo(body: SeedIn, user: CurrentUser, db: DB, now: Now):
    """Fill this account with synthetic data (only if it has no real data). Replaces any
    earlier demo data. Every generated row has `is_synthetic: true`."""
    result = demo.seed(
        db, user, body.profile, body.months, body.seed, now, budget_paise=body.budget_paise
    )
    return SeedOut(**asdict(result))


@router.delete("/data", response_model=WipeOut)
def wipe_demo(user: CurrentUser, db: DB):
    """Permanently delete all synthetic data of this account; real data is untouched."""
    return WipeOut(**asdict(demo.wipe(db, user)))
