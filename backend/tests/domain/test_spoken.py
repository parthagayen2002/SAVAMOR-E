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
        ("chai 20", "chai 20"),
        ("", ""),
    ],
)
def test_spell_numbers(text, expected):
    assert spell_numbers(text) == expected
