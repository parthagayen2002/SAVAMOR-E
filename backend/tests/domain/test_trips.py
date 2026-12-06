"""Trip plan: built-in kinds and the day sections a trip expense falls into."""

from datetime import date

from app.domain.trips import BUILT_IN_KEYS, BUILT_IN_KINDS, section_of, trip_days

START, END = date(2026, 11, 2), date(2026, 11, 6)


def test_built_in_kinds_in_order():
    assert [k.key for k in BUILT_IN_KINDS] == [
        "train",
        "bus",
        "flight",
        "cab",
        "hotel",
        "food",
        "tickets",
        "shopping",
        "other",
    ]
    assert (BUILT_IN_KINDS[0].name, BUILT_IN_KINDS[0].emoji) == ("Train", "🚆")
    assert BUILT_IN_KINDS[3].name == "Cab/Auto" and BUILT_IN_KINDS[6].name == "Tickets & entry"
    assert "other" in BUILT_IN_KEYS


def test_sections_before_days_after():
    before = section_of(date(2026, 10, 20), START, END)
    assert (before.key, before.day_number, before.label) == ("before", None, "Before the trip")
    first = section_of(START, START, END)
    assert (first.key, first.day_number, first.label) == ("day", 1, "Day 1 · Mon 2 Nov")
    assert section_of(END, START, END).label == "Day 5 · Fri 6 Nov"
    assert section_of(date(2026, 11, 7), START, END).label == "After the trip"
    days = [date(2026, 10, 20), START, END, date(2026, 11, 7)]
    assert [section_of(d, START, END).order for d in days] == [0, 1, 5, 6]


def test_trip_days_inclusive():
    assert trip_days(START, END) == 5
    assert trip_days(START, START) == 1
