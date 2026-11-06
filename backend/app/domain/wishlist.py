"""Wishlist cooling-off rules (Phase 5B), as pure functions.

An item you want waits 48 hours before it can be bought through the app. The idea is from
behavioural finance: most impulse wants fade within a day or two, so a short, enforced pause
filters them out without forbidding anything. "Still thinking" adds another day.
"""

import math
from dataclasses import dataclass
from datetime import datetime, timedelta

COOLING_HOURS = 48
EXTRA_WAIT_HOURS = 24

# Stored status → what the app shows. Waiting items are "cooling" until the time is up.
WAITING, BOUGHT, DROPPED = "waiting", "bought", "dropped"


def cooling_until(added_at: datetime, hours: int = COOLING_HOURS) -> datetime:
    return added_at + timedelta(hours=hours)


def wait_longer(current_until: datetime, now: datetime) -> datetime:
    """Another day from now, never earlier than the current end."""
    return max(current_until, now + timedelta(hours=EXTRA_WAIT_HOURS))


@dataclass(frozen=True)
class CoolingState:
    state: str  # cooling | ready | bought | dropped
    hours_left: int | None  # whole hours, rounded up; only while cooling


def state_of(status: str, until: datetime, now: datetime) -> CoolingState:
    if status != WAITING:
        return CoolingState(status, None)
    left = (until - now).total_seconds()
    if left > 0:
        return CoolingState("cooling", math.ceil(left / 3600))
    return CoolingState("ready", None)
