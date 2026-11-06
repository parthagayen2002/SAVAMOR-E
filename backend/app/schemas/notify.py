from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.common import OutModel

PUSH_TOKEN_PATTERN = r"^Expo(nent)?PushToken\[[A-Za-z0-9_\-]{10,180}\]$"


class DueBillOut(OutModel):
    name: str
    amount_paise: int
    bill_type: str


class MorningSummaryOut(OutModel):
    for_date: date
    title: str
    body: str
    has_budget: bool
    safe_to_spend_paise: int | None = Field(description="That day's daily allowance")
    deficit_paise: int
    days_left: int
    bills_due: list[DueBillOut]
    wishlist_ready: int = Field(description="Wishlist items whose wait is over by that day")
    facts: dict[str, str] = Field(description="Every value the wording may mention")
    rephrased: bool = Field(
        default=False, description="True if the AI reworded it (and it passed the fact check)"
    )


class DeviceIn(BaseModel):
    token: str = Field(pattern=PUSH_TOKEN_PATTERN, description="Expo push token")
    platform: Literal["android", "ios"]
    morning_hour: int | None = Field(default=None, ge=0, le=23, description="Null = no push")
    local_until: date | None = Field(
        default=None, description="Last day the phone already scheduled its own summary for"
    )


class DeviceOut(OutModel):
    platform: str
    morning_hour: int | None
    local_until: date | None
    last_sent_on: date | None
