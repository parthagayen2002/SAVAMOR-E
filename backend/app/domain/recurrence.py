"""Occurrence dates for recurring bills and income. Pure functions.

Semantics per frequency:
- monthly:  `day` of every month, clamped to month length (31 → Apr 30, Feb 28/29)
- yearly:   `day` of `month` every year, clamped (Feb 29 → Feb 28 in non-leap years)
- weekly:   ISO weekday `day` (1 = Monday … 7 = Sunday)
- biweekly: every 14 days from `anchor`, in both directions
- one_time: exactly `anchor`
Results are restricted to [active_from, active_to] ∩ [window_start, window_end], sorted.
"""

from dataclasses import dataclass
from datetime import date, timedelta

from app.domain.cycle import add_months, clamped_date
from app.domain.enums import Frequency


@dataclass(frozen=True, slots=True)
class Schedule:
    frequency: Frequency
    day: int | None = None
    month: int | None = None
    anchor: date | None = None
    active_from: date | None = None
    active_to: date | None = None


def occurrences(schedule: Schedule, window_start: date, window_end: date) -> list[date]:
    lo = max(window_start, schedule.active_from) if schedule.active_from else window_start
    hi = min(window_end, schedule.active_to) if schedule.active_to else window_end
    if lo > hi:
        return []
    match schedule.frequency:
        case Frequency.MONTHLY:
            return _monthly(_require(schedule.day, "day"), lo, hi)
        case Frequency.YEARLY:
            return _yearly(_require(schedule.month, "month"), _require(schedule.day, "day"), lo, hi)
        case Frequency.WEEKLY:
            return _weekly(_require(schedule.day, "day"), lo, hi)
        case Frequency.BIWEEKLY:
            return _every_n_days(_require(schedule.anchor, "anchor"), 14, lo, hi)
        case Frequency.ONE_TIME:
            anchor = _require(schedule.anchor, "anchor")
            return [anchor] if lo <= anchor <= hi else []
    raise ValueError(f"unsupported frequency {schedule.frequency}")


def is_occurrence(schedule: Schedule, day: date) -> bool:
    return occurrences(schedule, day, day) == [day]


def _require(value, name: str):
    if value is None:
        raise ValueError(f"schedule is missing `{name}`")
    return value


def _monthly(day: int, lo: date, hi: date) -> list[date]:
    out: list[date] = []
    y, m = lo.year, lo.month
    while (y, m) <= (hi.year, hi.month):
        d = clamped_date(y, m, day)
        if lo <= d <= hi:
            out.append(d)
        y, m = add_months(y, m, 1)
    return out


def _yearly(month: int, day: int, lo: date, hi: date) -> list[date]:
    out = []
    for y in range(lo.year, hi.year + 1):
        d = clamped_date(y, month, day)
        if lo <= d <= hi:
            out.append(d)
    return out


def _weekly(iso_weekday: int, lo: date, hi: date) -> list[date]:
    if not 1 <= iso_weekday <= 7:
        raise ValueError("weekly day must be an ISO weekday 1..7")
    first = lo + timedelta(days=(iso_weekday - lo.isoweekday()) % 7)
    return _step(first, 7, hi)


def _every_n_days(anchor: date, n: int, lo: date, hi: date) -> list[date]:
    first = anchor + timedelta(days=((lo - anchor).days + n - 1) // n * n)
    return _step(first, n, hi)


def _step(first: date, n: int, hi: date) -> list[date]:
    out = []
    d = first
    while d <= hi:
        out.append(d)
        d += timedelta(days=n)
    return out
