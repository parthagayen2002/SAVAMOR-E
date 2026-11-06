"""Purchase simulator rules (docs/FORECASTING.md §4.7): earliest date it fits, verdict, savings."""

from datetime import date

from app.domain.simulator import CyclePlan, earliest_fit, savings_taken, verdict

TODAY = date(2026, 11, 4)
NOV, DEC, JAN = date(2026, 11, 1), date(2026, 12, 1), date(2027, 1, 1)
ENDS = {NOV: date(2026, 11, 30), DEC: date(2026, 12, 31), JAN: date(2027, 1, 31)}


def cycles(spends, budget=None, income=None):
    return [
        CyclePlan(start, ENDS[start], spend, budget, income)
        for start, spend in zip((NOV, DEC, JAN), spends, strict=False)
    ]


def test_nothing_to_check_against():
    assert earliest_fit([], TODAY, 100, 0).status == "no_plan"
    assert earliest_fit(cycles([10, 10]), TODAY, 100, 0).status == "no_plan"


def test_budget_rule_checks_the_cycle_the_purchase_lands_in():
    plans = cycles([9_000, 5_000, 9_900], budget=10_000)
    fit = earliest_fit(plans, TODAY, 500, 0)
    assert (fit.status, fit.date, fit.basis) == ("fits_now", TODAY, "budget")
    fit = earliest_fit(plans, TODAY, 3_000, 0)
    assert (fit.status, fit.date) == ("fits_later", DEC)  # next cycle start, not today
    assert earliest_fit(plans, TODAY, 20_000, 0).status == "not_within_horizon"


def test_already_over_budget_without_the_purchase():
    plans = cycles([11_000, 9_500], budget=10_000)
    fit = earliest_fit(plans, TODAY, 1_000, 0)
    assert (fit.status, fit.date) == ("already_short", None)


def test_savings_rule_accumulates_what_is_left_over():
    # Income 100, savings 20 a cycle. Left over: Nov 25, Dec 30, Jan 30.
    plans = cycles([75, 70, 70], income=100)
    assert earliest_fit(plans, TODAY, 5, 20).status == "fits_now"
    # 14 > December's own spare (10), but November's unspent 5 carries over: fits in December.
    fit = earliest_fit(plans, TODAY, 14, 20)
    assert (fit.status, fit.date, fit.basis) == ("fits_later", DEC, "savings")
    assert earliest_fit(plans, TODAY, 30, 20).status == "not_within_horizon"


def test_savings_already_short_without_the_purchase():
    plans = cycles([75, 70, 70], income=100)
    assert earliest_fit(plans, TODAY, 1, 40).status == "already_short"


def test_income_wins_over_budget_as_the_rule():
    plans = cycles([75, 70], budget=50, income=100)  # over budget, but savings still fine
    assert earliest_fit(plans, TODAY, 1, 20).basis == "savings"


def test_verdict_says_how_the_numbers_come_out():
    common = dict(overrun_after=None, savings_taken_after=None)
    assert verdict(budget=None, projected_after=1, **common) == "no_budget"
    assert verdict(budget=100, projected_after=101, **common) == "over_budget"
    assert verdict(budget=100, projected_after=100, **common) == "fits"
    assert (
        verdict(budget=100, projected_after=90, overrun_after=0.25, savings_taken_after=0)
        == "tight"
    )
    assert (
        verdict(budget=100, projected_after=90, overrun_after=0.24, savings_taken_after=0) == "fits"
    )
    assert (
        verdict(budget=100, projected_after=90, overrun_after=None, savings_taken_after=1)
        == "tight"
    )


def test_savings_taken():
    assert savings_taken(None, 500, 100) is None
    assert savings_taken(1_000, 300, 600) == 0  # 400 left ≥ 300
    assert savings_taken(1_000, 300, 800) == 100
