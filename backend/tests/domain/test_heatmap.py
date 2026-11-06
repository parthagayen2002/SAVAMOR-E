from datetime import date, datetime

from app.domain.heatmap import (
    MIN_TIMED,
    calendar_summary,
    headline,
    hour_grid,
    hour_label,
    hour_range,
    part_of,
    peak,
    peak_sentence,
)


def at(day: int, hour: int, minute: int = 0) -> datetime:
    return datetime(2026, 11, day, hour, minute)  # 2 Nov 2026 is a Monday


def test_labels():
    assert [hour_label(h) for h in (0, 9, 12, 13, 23)] == [
        "12 am",
        "9 am",
        "12 pm",
        "1 pm",
        "11 pm",
    ]
    assert hour_range(18) == "6–7 pm"
    assert hour_range(11) == "11 am–12 pm"
    assert hour_range(23) == "11 pm–12 am"
    assert hour_range(0) == "12–1 am"


def test_parts_of_the_day_cover_every_hour_once():
    assert [part_of(h) for h in (4, 5, 11, 12, 16, 17, 20, 21, 0)] == [
        "night",
        "morning",
        "morning",
        "afternoon",
        "afternoon",
        "evening",
        "evening",
        "night",
        "night",
    ]


def test_grid_totals_and_peak():
    grid = hour_grid(
        [
            (at(2, 9, 10), 2_000),  # Mon 9 am
            (at(2, 9, 50), 3_000),  # same slot
            (at(6, 19), 40_000),  # Fri 7 pm
            (at(8, 13), 15_000),  # Sun 1 pm
        ]
    )
    assert [(c.weekday, c.hour, c.total_paise, c.count) for c in grid.cells] == [
        (0, 9, 5_000, 2),
        (4, 19, 40_000, 1),
        (6, 13, 15_000, 1),
    ]
    assert grid.by_weekday == [5_000, 0, 0, 0, 40_000, 0, 15_000]
    assert grid.by_hour[19] == 40_000 and sum(grid.by_hour) == 60_000
    assert grid.by_part == {"morning": 5_000, "afternoon": 15_000, "evening": 40_000, "night": 0}
    assert (grid.counted, grid.total_paise) == (4, 60_000)
    top = peak(grid)
    assert (top.weekday, top.hour) == (4, 19)
    assert peak_sentence(top) == "Busiest slot: Friday 7–8 pm, ₹400 over 1 purchase."


def test_peak_ties_prefer_more_purchases_then_earlier():
    grid = hour_grid([(at(2, 9), 1_000), (at(3, 9), 500), (at(3, 9), 500), (at(4, 8), 1_000)])
    assert (peak(grid).weekday, peak(grid).hour) == (1, 9)
    assert peak(hour_grid([])) is None and peak_sentence(None) is None


def test_headline_needs_enough_timed_purchases():
    few = hour_grid([(at(6, 19), 100)] * (MIN_TIMED - 1))
    assert headline(few).startswith("Add a few more expenses")
    many = hour_grid([(at(6, 19), 1_000)] * 8 + [(at(3, 9), 1_000)] * 2)
    assert headline(many) == (
        "Evening (5 pm–9 pm) is when you spend most: 80% of the money. Your biggest day is Friday."
    )


def test_calendar_summary_counts_only_days_so_far():
    days = {date(2026, 11, d): 0 for d in range(1, 31)}
    days[date(2026, 11, 2)] = 5_000
    days[date(2026, 11, 3)] = 9_000
    days[date(2026, 11, 20)] = 99_000  # future: ignored
    s = calendar_summary(days, date(2026, 11, 1), date(2026, 11, 4))
    assert (s.no_spend_days, s.spend_days, s.biggest_day, s.biggest_paise) == (
        2,
        2,
        date(2026, 11, 3),
        9_000,
    )
    empty = calendar_summary({date(2026, 11, 1): 0}, date(2026, 11, 1), date(2026, 11, 1))
    assert (empty.no_spend_days, empty.biggest_day, empty.biggest_paise) == (1, None, 0)
