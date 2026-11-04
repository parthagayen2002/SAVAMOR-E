"""Budget-cycle and local-day maths. Pure functions; no database, no wall clock.

A cycle starts on `start_day` of a month (clamped to that month's length, so 31 → Feb 28/29)
and ends the day before the next cycle starts. `start_day=1` is the calendar month. Cycles
are contiguous and non-overlapping for every start_day; tests check this exhaustively.
"""

import calendar
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo


def clamped_date(year: int, month: int, day: int) -> date:
    return date(year, month, min(day, calendar.monthrange(year, month)[1]))


def add_months(year: int, month: int, delta: int) -> tuple[int, int]:
    index = year * 12 + (month - 1) + delta
    return index // 12, index % 12 + 1


@dataclass(frozen=True, slots=True)
class Cycle:
    start: date
    end: date  # inclusive

    @property
    def length_days(self) -> int:
        return (self.end - self.start).days + 1

    def contains(self, day: date) -> bool:
        return self.start <= day <= self.end

    def days_left(self, today: date) -> int:
        """Days remaining including `today`. 0 if the cycle is over; full length if not begun."""
        if today > self.end:
            return 0
        return (self.end - max(today, self.start)).days + 1

    def days_elapsed_before(self, today: date) -> int:
        """Whole days of the cycle that finished before `today`."""
        return max(0, min((today - self.start).days, self.length_days))


def cycle_for(day: date, start_day: int) -> Cycle:
    if not 1 <= start_day <= 31:
        raise ValueError("start_day must be in 1..31")
    this_month_start = clamped_date(day.year, day.month, start_day)
    if day >= this_month_start:
        start = this_month_start
    else:
        y, m = add_months(day.year, day.month, -1)
        start = clamped_date(y, m, start_day)
    ny, nm = add_months(start.year, start.month, 1)
    next_start = clamped_date(ny, nm, start_day)
    return Cycle(start=start, end=next_start - timedelta(days=1))


def previous_cycle(cycle: Cycle, start_day: int) -> Cycle:
    return cycle_for(cycle.start - timedelta(days=1), start_day)


def local_date(instant: datetime, tz: ZoneInfo) -> date:
    if instant.tzinfo is None:
        raise ValueError("instant must be timezone-aware")
    return instant.astimezone(tz).date()


def local_range_to_utc(first_day: date, last_day: date, tz: ZoneInfo) -> tuple[datetime, datetime]:
    """[first_day 00:00 local, (last_day + 1) 00:00 local) as UTC instants — half-open."""
    start = datetime.combine(first_day, time.min, tzinfo=tz).astimezone(UTC)
    end = datetime.combine(last_day + timedelta(days=1), time.min, tzinfo=tz).astimezone(UTC)
    return start, end


def local_noon_utc(day: date, tz: ZoneInfo) -> datetime:
    """Representative instant for a date-only entry; noon keeps it on the same local day."""
    return datetime.combine(day, time(12, 0), tzinfo=tz).astimezone(UTC)
