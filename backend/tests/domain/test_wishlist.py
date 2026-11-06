from datetime import UTC, datetime, timedelta

from app.domain.wishlist import (
    COOLING_HOURS,
    cooling_until,
    state_of,
    wait_longer,
)

ADDED = datetime(2026, 11, 4, 6, 30, tzinfo=UTC)


def test_cooling_lasts_exactly_48_hours():
    until = cooling_until(ADDED)
    assert until - ADDED == timedelta(hours=COOLING_HOURS) == timedelta(hours=48)
    assert state_of("waiting", until, ADDED).state == "cooling"
    assert state_of("waiting", until, until - timedelta(seconds=1)).state == "cooling"
    assert state_of("waiting", until, until).state == "ready"  # the boundary counts as done
    assert state_of("waiting", until, until + timedelta(days=9)).state == "ready"


def test_hours_left_round_up_so_it_never_says_zero_while_locked():
    until = cooling_until(ADDED)
    assert state_of("waiting", until, ADDED).hours_left == 48
    assert state_of("waiting", until, ADDED + timedelta(minutes=1)).hours_left == 48
    assert state_of("waiting", until, until - timedelta(minutes=59)).hours_left == 1
    assert state_of("waiting", until, until - timedelta(seconds=1)).hours_left == 1
    assert state_of("waiting", until, until).hours_left is None


def test_decided_items_keep_their_status():
    until = cooling_until(ADDED)
    for status in ("bought", "dropped"):
        s = state_of(status, until, ADDED)
        assert (s.state, s.hours_left) == (status, None)


def test_still_thinking_adds_a_day_from_now_but_never_shortens():
    until = cooling_until(ADDED)
    later = until + timedelta(hours=5)  # ready, then "still thinking"
    assert wait_longer(until, later) == later + timedelta(hours=24)
    early = ADDED + timedelta(hours=1)  # 47 h still left: a day from now would shorten it
    assert wait_longer(until, early) == until
