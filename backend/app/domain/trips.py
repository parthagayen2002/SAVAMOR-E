"""Trip plan: built-in expense kinds and which day section a trip expense falls into.

Trip money is separate from the monthly budget: nothing here (or in the trips service) is read
by the dashboard, budget, heatmap, forecast or insights.
"""

from dataclasses import dataclass
from datetime import date
from typing import Literal

_WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


@dataclass(frozen=True)
class Kind:
    key: str
    name: str
    emoji: str


BUILT_IN_KINDS: tuple[Kind, ...] = (
    Kind("train", "Train", "🚆"),
    Kind("bus", "Bus", "🚌"),
    Kind("flight", "Flight", "✈️"),
    Kind("cab", "Cab/Auto", "🚕"),
    Kind("hotel", "Hotel", "🛏️"),
    Kind("food", "Food", "🍽️"),
    Kind("tickets", "Tickets & entry", "🎟️"),
    Kind("shopping", "Shopping", "🛍️"),
    Kind("other", "Other", "➕"),
)
BUILT_IN_KEYS: frozenset[str] = frozenset(k.key for k in BUILT_IN_KINDS)
BY_KEY: dict[str, Kind] = {k.key: k for k in BUILT_IN_KINDS}


@dataclass(frozen=True)
class Section:
    key: Literal["before", "day", "after"]
    day_number: int | None
    label: str
    order: int


def trip_days(start: date, end: date) -> int:
    """Days in the trip, counting both ends."""
    return (end - start).days + 1


def section_of(day: date, start: date, end: date) -> Section:
    """Before the trip (order 0), Day N (order N), or After the trip (order days + 1)."""
    if day < start:
        return Section("before", None, "Before the trip", 0)
    if day > end:
        return Section("after", None, "After the trip", trip_days(start, end) + 1)
    n = (day - start).days + 1
    label = f"Day {n} · {_WEEKDAYS[day.weekday()]} {day.day} {_MONTHS[day.month - 1]}"
    return Section("day", n, label, n)
