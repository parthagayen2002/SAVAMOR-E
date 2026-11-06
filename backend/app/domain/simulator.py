"""Purchase simulator: "Can I afford it?" (docs/FORECASTING.md §4.7). Pure arithmetic on paise.

The service gathers the numbers (projected spend per cycle, budgets, income, savings
contributions); this module only decides. A purchase is a one-off: it never changes the
day-to-day forecast, it is simply added to the cycle it falls in.
"""

from dataclasses import dataclass
from datetime import date
from typing import Literal

HORIZON_DAYS = 90
TIGHT_PROBABILITY = 0.25  # an overrun chance at or above this reads as "tight"


@dataclass(frozen=True, slots=True)
class CyclePlan:
    start: date
    end: date
    projected_spend: int  # central projection *without* the purchase
    budget: int | None
    income: int | None


FitStatus = Literal["fits_now", "fits_later", "not_within_horizon", "already_short", "no_plan"]


@dataclass(frozen=True, slots=True)
class EarliestFit:
    status: FitStatus
    date: date | None
    basis: Literal["savings", "budget"] | None


def _savings_ok(cycles: list[CyclePlan], contributions: int, price: int, buy_in: int | None):
    """With income: at every cycle end from the purchase on, the money left over since today's
    cycle began (income − spending, accumulated) still covers the savings contributions."""
    left = 0
    for k, c in enumerate(cycles):
        left += (c.income or 0) - c.projected_spend - (price if k == buy_in else 0)
        if (buy_in is None or k >= buy_in) and left < (k + 1) * contributions:
            return False
    return True


def _budget_ok(c: CyclePlan, price: int) -> bool:
    return c.budget is not None and c.projected_spend + price <= c.budget


def earliest_fit(
    cycles: list[CyclePlan], today: date, price: int, contributions: int
) -> EarliestFit:
    """Earliest day the purchase fits, checking whole cycles (within one cycle the day you buy
    does not change that cycle's total). The first cycle is the current one.

    - Income set → savings rule: buying in cycle c must keep income − spending ≥ savings
      contributions, accumulated, at every cycle end from c on.
    - No income, but budgets → budget rule: cycle c's projected spend + price ≤ its budget.
    """
    if not cycles:
        return EarliestFit("no_plan", None, None)
    has_income = any(c.income is not None for c in cycles)
    if not has_income and all(c.budget is None for c in cycles):
        return EarliestFit("no_plan", None, None)

    basis: Literal["savings", "budget"] = "savings" if has_income else "budget"
    for k, c in enumerate(cycles):
        fits = _savings_ok(cycles, contributions, price, k) if has_income else _budget_ok(c, price)
        if fits:
            return EarliestFit(
                "fits_now" if k == 0 else "fits_later", today if k == 0 else c.start, basis
            )

    baseline_ok = (
        _savings_ok(cycles, contributions, 0, None)
        if has_income
        else all(_budget_ok(c, 0) for c in cycles)
    )
    return EarliestFit("not_within_horizon" if baseline_ok else "already_short", None, basis)


Verdict = Literal["fits", "tight", "over_budget", "no_budget"]


def verdict(
    *,
    budget: int | None,
    projected_after: int,
    overrun_after: float | None,
    savings_taken_after: int | None,
) -> Verdict:
    """One word for the result card. Facts only: how the numbers come out, never what to do."""
    if budget is None:
        return "no_budget"
    if projected_after > budget:
        return "over_budget"
    if (overrun_after is not None and overrun_after >= TIGHT_PROBABILITY) or (
        savings_taken_after or 0
    ) > 0:
        return "tight"
    return "fits"


def savings_taken(income: int | None, contributions: int, projected_spend: int) -> int | None:
    """Rupees this cycle's spending would take from the savings contributions (§4.7)."""
    if income is None:
        return None
    return max(0, contributions - (income - projected_spend))
