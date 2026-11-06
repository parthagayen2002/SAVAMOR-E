"""EMIs, insurance premiums and savings plans (Phase 5E), as pure functions.

Everything here is counted from the user's own entries: due dates come from the schedule, money
put in comes from recorded contributions. Nothing is estimated: no interest rates, no market
prices, no returns. (Outstanding loan principal would need the interest rate and the bank's
schedule, so the app reports "EMIs left × EMI", which is what the user will actually pay.)
"""

from dataclasses import dataclass
from datetime import date, timedelta

from app.domain.enums import Frequency
from app.domain.recurrence import Schedule, occurrences

PER_YEAR = {Frequency.MONTHLY: 12, Frequency.YEARLY: 1, Frequency.WEEKLY: 52}


def per_year(frequency: Frequency) -> int:
    return PER_YEAR[frequency]


def monthly_equivalent(amount_paise: int, frequency: Frequency) -> int:
    """A yearly ₹12,000 premium is ₹1,000 a month."""
    return round(amount_paise * per_year(frequency) / 12)


@dataclass(frozen=True)
class EmiProgress:
    total: int | None  # instalments in the whole loan, if the user said
    done: int | None  # total − left
    left: int  # due dates from today to the last EMI (today's counts until the day is over)
    left_paise: int
    next_due: date | None
    last_due: date | None


def emi_progress(
    schedule: Schedule, amount_paise: int, today: date, total: int | None = None
) -> EmiProgress:
    """EMIs still to pay, from today to the last EMI date. With the loan's total instalments,
    also how many are done. (Tracking can start mid-loan: earlier EMIs were paid outside.)"""
    if schedule.active_to is None:
        raise ValueError("an EMI needs the date of the last EMI")
    remaining = occurrences(
        Schedule(schedule.frequency, schedule.day, active_to=schedule.active_to),
        today,
        schedule.active_to,
    )
    left = len(remaining)
    return EmiProgress(
        total=total,
        done=max(0, total - left) if total is not None else None,
        left=left,
        left_paise=left * amount_paise,
        next_due=remaining[0] if remaining else None,
        last_due=remaining[-1] if remaining else None,
    )


def next_due(schedule: Schedule, today: date) -> date | None:
    """The next due date from today, looking a little over a year ahead (covers yearly)."""
    found = occurrences(schedule, today, today + timedelta(days=400))
    return found[0] if found else None


def financial_year(today: date) -> tuple[date, date]:
    """India's financial year, 1 April to 31 March."""
    start_year = today.year if today.month >= 4 else today.year - 1
    return date(start_year, 4, 1), date(start_year + 1, 3, 31)


def fy_label(today: date) -> str:
    start, end = financial_year(today)
    return f"FY {start.year}–{str(end.year)[2:]}"
