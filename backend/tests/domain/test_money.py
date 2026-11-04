import pytest

from app.domain.money import format_inr, paise_to_rupees_str


@pytest.mark.parametrize(
    ("paise", "expected"),
    [
        (0, "₹0.00"),
        (99, "₹0.99"),
        (100_000, "₹1,000.00"),
        (10_000_000, "₹1,00,000.00"),
        (12_345_678_900, "₹12,34,56,789.00"),
        (-150_050, "-₹1,500.50"),
    ],
)
def test_format_inr_uses_indian_grouping(paise, expected):
    assert format_inr(paise) == expected


def test_paise_to_rupees_str():
    assert paise_to_rupees_str(12345) == "123.45"
    assert paise_to_rupees_str(5) == "0.05"
    assert paise_to_rupees_str(-5) == "-0.05"
