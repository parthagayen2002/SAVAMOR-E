from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from app.domain.cycle import (
    Cycle,
    cycle_for,
    local_date,
    local_noon_utc,
    local_range_to_utc,
    previous_cycle,
)

IST = ZoneInfo("Asia/Kolkata")


def test_calendar_month():
    assert cycle_for(date(2026, 11, 4), 1) == Cycle(date(2026, 11, 1), date(2026, 11, 30))


def test_custom_start_day_before_and_on_start():
    assert cycle_for(date(2026, 11, 4), 25) == Cycle(date(2026, 10, 25), date(2026, 11, 24))
    assert cycle_for(date(2026, 11, 25), 25) == Cycle(date(2026, 11, 25), date(2026, 12, 24))


def test_year_boundary():
    assert cycle_for(date(2026, 1, 5), 10) == Cycle(date(2025, 12, 10), date(2026, 1, 9))


@pytest.mark.parametrize(
    ("day", "expected"),
    [
        (date(2026, 2, 15), Cycle(date(2026, 1, 31), date(2026, 2, 27))),
        (date(2026, 2, 28), Cycle(date(2026, 2, 28), date(2026, 3, 30))),
        (date(2026, 3, 31), Cycle(date(2026, 3, 31), date(2026, 4, 29))),
        (date(2028, 2, 29), Cycle(date(2028, 2, 29), date(2028, 3, 30))),  # leap year
    ],
)
def test_start_day_31_clamps_to_month_length(day, expected):
    assert cycle_for(day, 31) == expected


def test_cycles_are_contiguous_for_every_start_day_over_seven_years():
    first, last = date(2023, 1, 1), date(2029, 12, 31)
    for start_day in range(1, 32):
        day = first
        cycle = cycle_for(day, start_day)
        while day <= last:
            assert cycle.contains(day)
            assert 28 <= cycle.length_days <= 31
            day += timedelta(days=1)
            if day > cycle.end:
                nxt = cycle_for(day, start_day)
                assert nxt.start == cycle.end + timedelta(days=1)
                assert previous_cycle(nxt, start_day) == cycle
                cycle = nxt


def test_days_left_includes_today():
    c = Cycle(date(2026, 11, 1), date(2026, 11, 30))
    assert c.days_left(date(2026, 11, 4)) == 27
    assert c.days_left(date(2026, 11, 30)) == 1
    assert c.days_left(date(2026, 12, 1)) == 0
    assert c.days_left(date(2026, 10, 20)) == 30
    assert c.days_elapsed_before(date(2026, 11, 4)) == 3


def test_invalid_start_day():
    with pytest.raises(ValueError):
        cycle_for(date(2026, 1, 1), 0)
    with pytest.raises(ValueError):
        cycle_for(date(2026, 1, 1), 32)


def test_ist_day_boundary():
    assert local_date(datetime(2026, 10, 31, 18, 29, 59, tzinfo=UTC), IST) == date(2026, 10, 31)
    assert local_date(datetime(2026, 10, 31, 18, 30, tzinfo=UTC), IST) == date(2026, 11, 1)


def test_local_range_is_half_open_in_utc():
    start, end = local_range_to_utc(date(2026, 11, 1), date(2026, 11, 30), IST)
    assert start == datetime(2026, 10, 31, 18, 30, tzinfo=UTC)
    assert end == datetime(2026, 11, 30, 18, 30, tzinfo=UTC)


def test_local_noon_stays_on_the_same_local_day():
    for tz in (IST, ZoneInfo("Pacific/Kiritimati"), ZoneInfo("Pacific/Pago_Pago")):
        assert local_date(local_noon_utc(date(2026, 3, 8), tz), tz) == date(2026, 3, 8)


def test_naive_instant_rejected():
    with pytest.raises(ValueError):
        local_date(datetime(2026, 1, 1), IST)
