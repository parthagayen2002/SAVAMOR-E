from datetime import date

import pytest

from app.domain.ledger import runway, safe_to_spend


def sts(**overrides):
    base = dict(
        budget_paise=3_000_000,
        spent_before_today_paise=1_000_000,
        unpaid_bills_paise=500_000,
        bills_paid_today_paise=0,
        spent_today_paise=20_000,
        days_left=27,
    )
    return safe_to_spend(**(base | overrides))


def test_formula():
    s = sts()
    assert s.daily_allowance_paise == 1_500_000 // 27  # (30k − 10k − 5k) / 27 days
    assert s.left_today_paise == s.daily_allowance_paise - 20_000
    assert s.bills_reserved_paise == 500_000
    assert not s.is_deficit


def test_paying_a_bill_today_changes_neither_allowance_nor_left_today():
    before = sts(unpaid_bills_paise=1_800_000 + 50_000, spent_today_paise=20_000)
    after = sts(
        unpaid_bills_paise=50_000,
        bills_paid_today_paise=1_800_000,
        spent_today_paise=20_000 + 1_800_000,
    )
    assert after.daily_allowance_paise == before.daily_allowance_paise
    assert after.left_today_paise == before.left_today_paise


def test_allowance_is_fixed_for_the_day_as_spending_happens():
    morning = sts(spent_today_paise=0)
    evening = sts(spent_today_paise=90_000)
    assert morning.daily_allowance_paise == evening.daily_allowance_paise
    assert evening.left_today_paise == morning.left_today_paise - 90_000


def test_deficit():
    s = sts(
        spent_before_today_paise=2_800_000, unpaid_bills_paise=500_000, spent_today_paise=10_000
    )
    assert s.is_deficit and s.deficit_paise == 300_000
    assert s.daily_allowance_paise == 0
    assert s.left_today_paise == -10_000


def test_last_day_gets_everything_left():
    assert sts(days_left=1).daily_allowance_paise == 1_500_000


def test_days_left_must_be_positive():
    with pytest.raises(ValueError):
        sts(days_left=0)


def rw(**overrides):
    base = dict(
        budget_paise=3_000_000,
        spent_so_far_paise=1_000_000,
        average_daily_variable_paise=50_000,
        unpaid_bills=[],
        today=date(2026, 11, 4),
        cycle_end=date(2026, 11, 30),
    )
    return runway(**(base | overrides))


def test_runway_within_budget():
    r = rw()
    assert r.projected_total_paise == 1_000_000 + 26 * 50_000
    assert r.runs_out_on is None
    assert r.spare_paise == 3_000_000 - 2_300_000 and r.over_by_paise == 0


def test_runway_crossing_date_and_bills_on_due_dates():
    # ₹10k + rent ₹18k on the 5th = ₹28.5k by the 5th; +₹500/day passes ₹30k on the 9th
    r = rw(unpaid_bills=[(date(2026, 11, 5), 1_800_000)])
    assert r.runs_out_on == date(2026, 11, 9)
    assert r.over_by_paise == 1_000_000 + 1_800_000 + 26 * 50_000 - 3_000_000


def test_overdue_bill_lands_today_and_already_over_means_today():
    r = rw(spent_so_far_paise=2_900_000, unpaid_bills=[(date(2026, 11, 2), 200_000)])
    assert r.runs_out_on == date(2026, 11, 4)


def test_runway_on_last_day_of_cycle():
    r = rw(today=date(2026, 11, 30))
    assert r.projected_total_paise == 1_000_000
