"""Spoken numbers → digits, so "chai twenty rupees" reads like "chai 20 rupees"."""

import pytest

from app.domain.parsing.spoken import spell_numbers


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("chai twenty rupees", "chai 20 rupees"),
        ("two hundred fifty for petrol", "250 for petrol"),
        ("two hundred and fifty for petrol", "250 for petrol"),
        ("one thousand five hundred electricity", "1500 electricity"),
        ("fifteen hundred rent share", "1500 rent share"),
        ("two lakh car repair", "200000 car repair"),
        ("Twenty Five for parking", "25 for parking"),
        ("auto eighty and chai twenty", "auto 80 and chai 20"),
        ("bread and butter 60", "bread and butter 60"),
        # Indian shorthand: "three fifty" is 350, "one fifteen" 115, "nine ninety nine" 999.
        ("swiggy three fifty", "swiggy 350"),
        ("one fifteen for chai", "115 for chai"),
        ("two twenty five auto", "225 auto"),
        ("nine ninety nine", "999"),
        ("twenty five", "25"),
        ("five hundred", "500"),
        ("chai 20", "chai 20"),
        ("", ""),
    ],
)
def test_spell_numbers(text, expected):
    assert spell_numbers(text) == expected
