"""When you spend: a weekday × hour grid and a calendar of days (Phase 5C). Pure functions.

Only day-to-day spending is counted (variable and one-off expenses); bills are left out because
their timing is set by the biller, not by habit. The hour grid also leaves out expenses saved
without a time, rather than guessing one.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime

from app.domain.money import format_rupees

WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
# (key, label, first hour, end hour exclusive); night wraps past midnight.
PARTS_OF_DAY = [
    ("morning", "Morning", 5, 12),
    ("afternoon", "Afternoon", 12, 17),
    ("evening", "Evening", 17, 21),
    ("night", "Night", 21, 5),
]
MIN_TIMED = 10  # fewer timed purchases than this: no "pattern" sentence


def part_of(hour: int) -> str:
    for key, _label, first, end in PARTS_OF_DAY:
        if first < end and first <= hour < end:
            return key
    return "night"


def hour_label(hour: int) -> str:
    """0 → "12 am", 13 → "1 pm"."""
    suffix = "am" if hour < 12 else "pm"
    h = hour % 12 or 12
    return f"{h} {suffix}"


def hour_range(hour: int) -> str:
    """18 → "6–7 pm"; 11 → "11 am–12 pm"."""
    a, b = hour_label(hour), hour_label((hour + 1) % 24)
    if a.split()[1] == b.split()[1]:
        return f"{a.split()[0]}–{b}"
    return f"{a}–{b}"


@dataclass(frozen=True)
class Cell:
    weekday: int  # 0 = Monday
    hour: int
    total_paise: int
    count: int


@dataclass(frozen=True)
class HourGrid:
    cells: list[Cell]  # non-empty cells only
    by_weekday: list[int]  # 7 totals
    by_hour: list[int]  # 24 totals
    by_part: dict[str, int]
    counted: int
    total_paise: int


def hour_grid(spends: Iterable[tuple[datetime, int]]) -> HourGrid:
    """`spends`: (local wall-clock time, amount) pairs."""
    totals: dict[tuple[int, int], list[int]] = {}
    for when, amount in spends:
        cell = totals.setdefault((when.weekday(), when.hour), [0, 0])
        cell[0] += amount
        cell[1] += 1
    cells = [Cell(d, h, t, c) for (d, h), (t, c) in sorted(totals.items())]
    by_weekday, by_hour = [0] * 7, [0] * 24
    by_part = {key: 0 for key, *_ in PARTS_OF_DAY}
    for c in cells:
        by_weekday[c.weekday] += c.total_paise
        by_hour[c.hour] += c.total_paise
        by_part[part_of(c.hour)] += c.total_paise
    return HourGrid(
        cells=cells,
        by_weekday=by_weekday,
        by_hour=by_hour,
        by_part=by_part,
        counted=sum(c.count for c in cells),
        total_paise=sum(c.total_paise for c in cells),
    )


def peak(grid: HourGrid) -> Cell | None:
    """The single busiest hour slot: most money; ties → more purchases, then earlier."""
    if not grid.cells:
        return None
    return max(grid.cells, key=lambda c: (c.total_paise, c.count, -c.weekday, -c.hour))


def headline(grid: HourGrid) -> str:
    if grid.counted < MIN_TIMED:
        return "Add a few more expenses with a time to see when you usually spend."
    key, share = max(
        ((k, v / grid.total_paise) for k, v in grid.by_part.items()), key=lambda kv: kv[1]
    )
    label, first, end = next((lbl, f, e) for k, lbl, f, e in PARTS_OF_DAY if k == key)
    busiest = max(range(7), key=lambda d: (grid.by_weekday[d], -d))
    return (
        f"{label} ({hour_label(first)}–{hour_label(end)}) is when you spend most: "
        f"{round(share * 100)}% of the money. Your biggest day is {WEEKDAYS[busiest]}."
    )


@dataclass(frozen=True)
class CalendarSummary:
    no_spend_days: int  # days so far (up to today) with nothing spent
    biggest_day: date | None
    biggest_paise: int
    spend_days: int


def calendar_summary(days: dict[date, int], first: date, last_so_far: date) -> CalendarSummary:
    so_far = [d for d in days if first <= d <= last_so_far]
    spent = {d: v for d, v in days.items() if v > 0 and first <= d <= last_so_far}
    biggest = max(spent, key=lambda d: (spent[d], d), default=None)
    return CalendarSummary(
        no_spend_days=sum(1 for d in so_far if days[d] == 0),
        biggest_day=biggest,
        biggest_paise=spent.get(biggest, 0) if biggest else 0,
        spend_days=len(spent),
    )


def peak_sentence(cell: Cell | None) -> str | None:
    if cell is None:
        return None
    times = "purchase" if cell.count == 1 else "purchases"
    return (
        f"Busiest slot: {WEEKDAYS[cell.weekday]} {hour_range(cell.hour)}, "
        f"{format_rupees(cell.total_paise)} over {cell.count} {times}."
    )
