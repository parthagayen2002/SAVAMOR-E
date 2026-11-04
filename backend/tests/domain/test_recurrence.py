from datetime import date

import pytest

from app.domain.enums import Frequency
from app.domain.recurrence import Schedule, is_occurrence, occurrences


def test_monthly_clamps_to_month_length():
    s = Schedule(Frequency.MONTHLY, day=31)
    assert occurrences(s, date(2026, 1, 1), date(2026, 4, 30)) == [
        date(2026, 1, 31),
        date(2026, 2, 28),
        date(2026, 3, 31),
        date(2026, 4, 30),
    ]


def test_monthly_respects_window_edges():
    s = Schedule(Frequency.MONTHLY, day=5)
    assert occurrences(s, date(2026, 11, 5), date(2026, 12, 4)) == [date(2026, 11, 5)]
    assert occurrences(s, date(2026, 11, 6), date(2026, 12, 4)) == []


def test_yearly_feb_29():
    s = Schedule(Frequency.YEARLY, day=29, month=2)
    assert occurrences(s, date(2026, 1, 1), date(2028, 12, 31)) == [
        date(2026, 2, 28),
        date(2027, 2, 28),
        date(2028, 2, 29),
    ]


def test_weekly_iso_weekday():
    s = Schedule(Frequency.WEEKLY, day=1)  # Mondays
    assert occurrences(s, date(2026, 11, 1), date(2026, 11, 30)) == [
        date(2026, 11, 2),
        date(2026, 11, 9),
        date(2026, 11, 16),
        date(2026, 11, 23),
        date(2026, 11, 30),
    ]


def test_weekly_rejects_bad_weekday():
    with pytest.raises(ValueError):
        occurrences(Schedule(Frequency.WEEKLY, day=8), date(2026, 1, 1), date(2026, 1, 31))


def test_biweekly_extends_both_directions_from_anchor():
    s = Schedule(Frequency.BIWEEKLY, anchor=date(2026, 11, 13))
    assert occurrences(s, date(2026, 10, 20), date(2026, 12, 15)) == [
        date(2026, 10, 30),
        date(2026, 11, 13),
        date(2026, 11, 27),
        date(2026, 12, 11),
    ]


def test_one_time():
    s = Schedule(Frequency.ONE_TIME, anchor=date(2026, 11, 20))
    assert occurrences(s, date(2026, 11, 1), date(2026, 11, 30)) == [date(2026, 11, 20)]
    assert occurrences(s, date(2026, 12, 1), date(2026, 12, 31)) == []


def test_active_range_limits_occurrences():
    s = Schedule(
        Frequency.MONTHLY, day=10, active_from=date(2026, 2, 15), active_to=date(2026, 5, 9)
    )
    assert occurrences(s, date(2026, 1, 1), date(2026, 12, 31)) == [
        date(2026, 3, 10),
        date(2026, 4, 10),
    ]


def test_is_occurrence():
    s = Schedule(Frequency.MONTHLY, day=31)
    assert is_occurrence(s, date(2026, 2, 28))
    assert not is_occurrence(s, date(2026, 2, 27))


def test_missing_field_raises():
    with pytest.raises(ValueError):
        occurrences(Schedule(Frequency.MONTHLY), date(2026, 1, 1), date(2026, 1, 31))
    with pytest.raises(ValueError):
        occurrences(Schedule(Frequency.BIWEEKLY), date(2026, 1, 1), date(2026, 1, 31))
