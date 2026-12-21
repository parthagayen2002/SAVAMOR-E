"""Typed shorthand → drafts. Today is Friday 6 Nov 2026."""

from datetime import date

import pytest

from app.domain.parsing.natural import parse_natural

TODAY = date(2026, 11, 6)


def one(text):
    [d] = parse_natural(text, TODAY)
    return d


def test_spoken_number_words():
    d = one("chai twenty rupees")
    assert (d.amount_paise, d.description, d.category) == (2_000, "chai", "Food")
    d = one("two hundred and fifty for petrol")
    assert (d.amount_paise, d.description, d.category) == (25_000, "petrol", "Transport")


@pytest.mark.parametrize(
    ("text", "items"),
    [
        ("auto 80 and chai 20", [(8_000, "auto", "Transport"), (2_000, "chai", "Food")]),
        ("chai 20 auto 80", [(2_000, "chai", "Food"), (8_000, "auto", "Transport")]),
        (
            "chai 20 rupees uber 500 rupees",
            [(2_000, "chai", "Food"), (50_000, "uber", "Transport")],
        ),
        ("bread and butter 60", [(6_000, "bread and butter", None)]),  # unchanged from before
        ("2 samosa 30", [(3_000, "2 samosa", "Food")]),  # unchanged: a quantity is not an item
        ("chai 20 on 3 nov", [(2_000, "chai", "Food")]),  # a date's number is not an item
        ("I spent 200 on lunch", [(20_000, "lunch", "Food")]),
        ("chai 20 rupee", [(2_000, "chai", "Food")]),
    ],
)
def test_spoken_style(text, items):
    drafts = parse_natural(text, TODAY)
    assert [(d.amount_paise, d.description, d.category) for d in drafts] == items


def test_several_items_in_one_line():
    drafts = parse_natural("chai 20, auto 80 yesterday; lunch 150 at canteen", TODAY)
    assert [(d.amount_paise, d.date, d.description, d.merchant, d.category) for d in drafts] == [
        (2_000, TODAY, "chai", None, "Food"),
        (8_000, date(2026, 11, 5), "auto", None, "Transport"),
        (15_000, TODAY, "lunch", "Canteen", "Food"),
    ]
    assert all(d.confidence == 1.0 and d.problems == [] for d in drafts)


@pytest.mark.parametrize(
    ("text", "amount", "day", "description", "merchant", "category"),
    [
        (
            "₹1,200 shoes from Decathlon on 3 nov",
            120_000,
            date(2026, 11, 3),
            "shoes",
            "Decathlon",
            "Shopping",
        ),
        ("movie 1.2k last friday", 120_000, date(2026, 10, 30), "movie", None, "Entertainment"),
        ("2 samosa 30", 3_000, TODAY, "2 samosa", None, "Food"),
        ("uber 245.50 2 days ago", 24_550, date(2026, 11, 4), "uber", None, "Transport"),
        ("paid 500 rs for recharge", 50_000, TODAY, "recharge", None, "Bills & subscriptions"),
        ("metro 90 monday", 9_000, date(2026, 11, 2), "metro", None, "Transport"),
        ("1,250 groceries at dmart", 125_000, TODAY, "groceries", "Dmart", "Food"),
        ("dinner 450 at 9pm", 45_000, TODAY, "dinner", None, "Food"),
        ("xerox rs 12 nov 2", 1_200, date(2026, 11, 2), "xerox", None, "Education"),
        ("gift 300 day before yesterday", 30_000, date(2026, 11, 4), "gift", None, None),
        ("bread and butter 60", 6_000, TODAY, "bread and butter", None, None),
    ],
)
def test_reads_common_shorthand(text, amount, day, description, merchant, category):
    d = one(text)
    assert (d.amount_paise, d.date, d.description, d.merchant, d.category) == (
        amount,
        day,
        description,
        merchant,
        category,
    )


def test_missing_amount_and_future_dates_are_flagged_not_guessed():
    d = one("netflix")
    assert d.amount_paise is None and d.problems == ["No amount found."] and d.confidence < 0.6
    d = one("concert 900 on 20/12/26")
    assert d.date == TODAY and d.problems == ["That date is in the future, so today is used."]


def test_blank_and_too_many_items():
    assert parse_natural("  \n ; ,", TODAY) == []
    assert len(parse_natural(", ".join(f"chai {i + 10}" for i in range(80)), TODAY)) == 50
