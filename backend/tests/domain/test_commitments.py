from datetime import date

from app.domain.commitments import (
    emi_progress,
    financial_year,
    fy_label,
    monthly_equivalent,
    next_due,
)
from app.domain.enums import Frequency
from app.domain.recurrence import Schedule

TODAY = date(2026, 11, 4)


def emi(day=5, last=date(2027, 4, 5), start=TODAY):
    return Schedule(Frequency.MONTHLY, day=day, active_from=start, active_to=last)


def test_emis_left_count_from_today_to_the_last_emi():
    p = emi_progress(emi(), 450_000, TODAY)
    # 5 Nov, 5 Dec, 5 Jan, 5 Feb, 5 Mar, 5 Apr
    assert (p.left, p.left_paise) == (6, 2_700_000)
    assert (p.next_due, p.last_due) == (date(2026, 11, 5), date(2027, 4, 5))
    assert (p.total, p.done) == (None, None)


def test_with_the_loans_total_it_also_says_how_many_are_done():
    p = emi_progress(emi(), 450_000, TODAY, total=24)
    assert (p.total, p.done, p.left) == (24, 18, 6)
    # tracking can start mid-loan: EMIs before the start date still count as done
    late_start = emi(start=date(2027, 1, 1))
    assert emi_progress(late_start, 450_000, TODAY, total=24).left == 6


def test_due_today_counts_as_left_and_a_finished_loan_has_none():
    on_the_day = emi_progress(emi(day=4, last=date(2026, 12, 4)), 1_000, TODAY)
    assert (on_the_day.left, on_the_day.next_due) == (2, TODAY)
    done = emi_progress(emi(last=date(2026, 10, 5), start=date(2026, 1, 1)), 1_000, TODAY, total=10)
    assert (done.left, done.left_paise, done.done, done.next_due) == (0, 0, 10, None)


def test_more_left_than_the_stated_total_never_goes_negative():
    assert emi_progress(emi(), 1_000, TODAY, total=3).done == 0


def test_monthly_equivalent():
    assert monthly_equivalent(1_200_000, Frequency.YEARLY) == 100_000
    assert monthly_equivalent(250_000, Frequency.MONTHLY) == 250_000
    assert monthly_equivalent(1_000_001, Frequency.YEARLY) == 83_333


def test_next_renewal():
    yearly = Schedule(Frequency.YEARLY, day=15, month=3, active_from=date(2025, 3, 15))
    assert next_due(yearly, TODAY) == date(2027, 3, 15)
    assert next_due(yearly, date(2027, 3, 15)) == date(2027, 3, 15)
    ended = Schedule(Frequency.YEARLY, day=15, month=3, active_to=date(2026, 3, 15))
    assert next_due(ended, TODAY) is None


def test_indian_financial_year():
    assert financial_year(TODAY) == (date(2026, 4, 1), date(2027, 3, 31))
    assert financial_year(date(2027, 3, 31)) == (date(2026, 4, 1), date(2027, 3, 31))
    assert financial_year(date(2027, 4, 1)) == (date(2027, 4, 1), date(2028, 3, 31))
    assert fy_label(TODAY) == "FY 2026–27"
