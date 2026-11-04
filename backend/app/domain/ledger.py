"""Safe to Spend Today and run-rate runway. Pure arithmetic on paise; no DB, no clock.

Safe to Spend Today (decision D1 + review answer 1):

    reserved     = unpaid bills this cycle (incl. overdue) + bills paid *today*
    available    = budget − spent before today − reserved
    allowance    = max(0, available) // days_left            ← fixed for the whole day
    left today   = allowance − (spent today − bills paid today)

Bills paid today stay "reserved" for the rest of the day, so marking rent as paid moves money
from "reserved" to "spent" without changing today's allowance or "left today". From tomorrow the
payment is simply part of "spent before today".
"""

from dataclasses import dataclass
from datetime import date, timedelta


@dataclass(frozen=True, slots=True)
class SafeToSpend:
    daily_allowance_paise: int
    left_today_paise: int  # negative when today's spending already exceeds the allowance
    is_deficit: bool  # budget can't cover what's spent + reserved bills
    deficit_paise: int
    # inputs, returned so the app can explain the number ("Why this amount?")
    budget_paise: int
    spent_before_today_paise: int
    bills_reserved_paise: int
    days_left: int


def safe_to_spend(
    *,
    budget_paise: int,
    spent_before_today_paise: int,
    unpaid_bills_paise: int,
    bills_paid_today_paise: int,
    spent_today_paise: int,
    days_left: int,
) -> SafeToSpend:
    if days_left < 1:
        raise ValueError("days_left must be at least 1 (today counts)")
    reserved = unpaid_bills_paise + bills_paid_today_paise
    available = budget_paise - spent_before_today_paise - reserved
    allowance = max(0, available) // days_left
    return SafeToSpend(
        daily_allowance_paise=allowance,
        left_today_paise=allowance - (spent_today_paise - bills_paid_today_paise),
        is_deficit=available < 0,
        deficit_paise=max(0, -available),
        budget_paise=budget_paise,
        spent_before_today_paise=spent_before_today_paise,
        bills_reserved_paise=reserved,
        days_left=days_left,
    )


@dataclass(frozen=True, slots=True)
class Runway:
    projected_total_paise: int
    runs_out_on: date | None  # first day projected spending exceeds the budget
    spare_paise: int  # budget − projected total, if ≥ 0
    over_by_paise: int  # projected total − budget, if > 0


def runway(
    *,
    budget_paise: int,
    spent_so_far_paise: int,
    average_daily_variable_paise: int,
    unpaid_bills: list[tuple[date, int]],
    today: date,
    cycle_end: date,
) -> Runway:
    """Rough run-rate projection ("at this pace"): today's actual spending, then the average
    daily variable spend for every remaining day, plus each unpaid bill on its due date
    (overdue bills land today). Replaced by the tiered forecast in Phase 3."""
    bills_by_day: dict[date, int] = {}
    for due, amount in unpaid_bills:
        day = max(due, today)
        bills_by_day[day] = bills_by_day.get(day, 0) + amount

    total = spent_so_far_paise + bills_by_day.get(today, 0)
    runs_out_on = today if total > budget_paise else None
    day = today + timedelta(days=1)
    while day <= cycle_end:
        total += average_daily_variable_paise + bills_by_day.get(day, 0)
        if runs_out_on is None and total > budget_paise:
            runs_out_on = day
        day += timedelta(days=1)
    return Runway(
        projected_total_paise=total,
        runs_out_on=runs_out_on,
        spare_paise=max(0, budget_paise - total),
        over_by_paise=max(0, total - budget_paise),
    )
