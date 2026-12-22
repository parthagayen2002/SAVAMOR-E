"""Reading a photographed bill's text (phone OCR) into one expense: total, shop and date (D34)."""

import datetime as dt

import pytest

from app.domain.parsing.bill import parse_bill

TODAY = dt.date(2026, 11, 20)

RESTAURANT = """CHAI POINT
Koramangala, Bengaluru 560034
GSTIN: 29ABCDE1234F1Z5
TAX INVOICE
Bill No: 1234   Date: 05/11/2026
Item          Qty   Amt
Masala Chai    2   60.00
Samosa         1   25.00
Sub Total          85.00
CGST 2.5%           2.13
SGST 2.5%           2.13
Grand Total        89.26
Round off          -0.26
Net Amount         89.00
Thank you! Visit again"""

SUPERMARKET = """FRESH MART
Ph: 080-41234567
Date 18-Nov-26 7:42 PM
Toor Dal 1kg     180.00
Basmati Rice 5kg 950.00
Milk 500ml        30.00
Total Qty: 7
TOTAL ₹ 1,250.50
Cash             1,300.00
Change              49.50
Total Savings      120.00
You saved Rs 120.00"""


def test_restaurant_bill_takes_the_final_amount_shop_and_date():
    bill = parse_bill(RESTAURANT, TODAY)
    assert (bill.kind, bill.amount_paise, bill.merchant, bill.date) == (
        "debit",
        8_900,
        "Chai Point",
        dt.date(2026, 11, 5),
    )
    assert bill.merchant_raw == "CHAI POINT"


def test_supermarket_ignores_quantity_savings_cash_and_change():
    bill = parse_bill(SUPERMARKET, TODAY)
    assert (bill.amount_paise, bill.merchant, bill.date) == (
        125_050,
        "Fresh Mart",
        dt.date(2026, 11, 18),
    )


@pytest.mark.parametrize(
    ("text", "paise"),
    [
        ("Grand Total\n450.00\nThank you", 45_000),  # the amount on the next line
        ("Sub Total 400\nCGST 2.5% 10.00\nSGST 2.5% 10.00\nTotal 420", 42_000),
        ("T0TAL: Rs. 99/-", 9_900),  # OCR read the O as a zero
        ("Grand Total 300.00\nTotal Qty 3\nTotal Savings 20.00", 30_000),
        ("Amount Payable: 640.00\nTotal Items: 4", 64_000),
        ("Total 85.00\nGrand Total 89.00\nPaid by UPI 89.00", 8_900),
        ("Bill Amount Rs.1,099", 109_900),
    ],
)
def test_total_lines(text, paise):
    assert parse_bill(text, TODAY).amount_paise == paise


def test_no_total_line_leaves_the_amount_for_the_person():
    bill = parse_bill("Thank you\nVisit again\n120.00 345.00", TODAY)
    assert (bill.kind, bill.amount_paise) == ("debit", None)


def test_shop_name_skips_invoice_headings():
    text = "TAX INVOICE\nGSTIN 29ABCDE1234F1Z5\nHotel Saravana Bhavan\nTotal 250.00"
    assert parse_bill(text, TODAY).merchant == "Hotel Saravana Bhavan"


def test_no_shop_name_when_the_top_is_only_numbers():
    assert parse_bill("12345 678\n05/11/2026\nTotal 50.00", TODAY).merchant is None


@pytest.mark.parametrize("written", ["05/11/2024", "05/12/2026"])
def test_dates_far_back_or_in_the_future_are_ignored(written):
    assert parse_bill(f"Shop\nDate {written}\nTotal 10", TODAY).date is None


def test_empty_text_finds_nothing():
    bill = parse_bill("   \n ", TODAY)
    assert (bill.amount_paise, bill.merchant, bill.date) == (None, None, None)
