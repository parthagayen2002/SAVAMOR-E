"""Bank statement CSVs in three common layouts (made-up rows, real column styles)."""

from datetime import date

import pytest

from app.domain.parsing.statement import StatementError, merchant_from_narration, parse_statement

# Separate withdrawal / deposit columns, a few lines of account info before the header.
HDFC_STYLE = """HDFC BANK Ltd.,,,,,,
Account No : XXXXXXXX1234,,,,,,
Statement From : 01/11/26 To : 05/11/26,,,,,,
Date,Narration,Chq./Ref.No.,Value Dt,Withdrawal Amt.,Deposit Amt.,Closing Balance
01/11/26,UPI-SWIGGY-SWIGGY8@YBL-YESB0YBLUPI-631012345678-PAYMENT,0000631012345678,01/11/26,"1,250.00",,"48,750.00"
02/11/26,POS 416021XXXXXX1234 AMAZON PAY INDIA,000000000123,02/11/26,499.00,,"48,251.00"
03/11/26,NEFT CR-ICIC0000123-ACME TECHNOLOGIES PVT LTD-N123456789,N123456789,03/11/26,,"55,000.00","1,03,251.00"
04/11/26,ATW-416021XXXXXX1234-S1ANBG12-BANGALORE,000000000456,04/11/26,"2,000.00",,"1,01,251.00"
05/11/26,"NEFT DR-HDFC0001234-NOBROKER TECHNOLOGIES-NETBANK, MUM-N987654321",N987654321,05/11/26,"18,000.00",,"83,251.00"
,,,,,,
STATEMENT SUMMARY :-,,,,,,
"""

# SBI-like: tab separated, Debit / Credit columns, "Txn Date" and "Description".
SBI_STYLE = (
    "Txn Date\tValue Date\tDescription\tRef No./Cheque No.\tDebit\tCredit\tBalance\n"
    "4 Nov 2026\t4 Nov 2026\tTO TRANSFER-UPI/DR/631011112222/CHAI POI/YESB/paytmqr12/Payment\t"
    "TRANSFER TO 4897\t120.00\t \t5,880.00\n"
    "5 Nov 2026\t5 Nov 2026\tBY TRANSFER-UPI/CR/631033334444/RAHUL/SBIN/rahul@okicici/UPI\t"
    "TRANSFER FROM 4897\t \t500.00\t6,380.00\n"
)

# One amount column with a Dr/Cr column (and a negative amount without one).
SINGLE_AMOUNT = """Transaction Date,Transaction Details,Amount (INR),Dr/Cr
05-11-2026,UPI/631055556666/Payment from Ph/zomato@hdfcbank/HDFC BANK,450.00,Dr
05-11-2026,UPI/631066667777/Refund/amazon@apl/ICICI,99.00,Cr
06-11-2026,Opening balance,,
"""

NEGATIVE = """Date,Description,Amount
2026-11-03,Uber India Systems,-245.50
2026-11-04,Salary,55000
"""


def test_separate_withdrawal_and_deposit_columns():
    rows = parse_statement(HDFC_STYLE)
    assert [(r.kind, r.amount_paise, r.date, r.merchant) for r in rows] == [
        ("debit", 125_000, date(2026, 11, 1), "Swiggy"),
        ("debit", 49_900, date(2026, 11, 2), "Amazon Pay"),
        ("credit", 5_500_000, date(2026, 11, 3), None),
        ("debit", 200_000, date(2026, 11, 4), "ATM cash"),
        ("debit", 1_800_000, date(2026, 11, 5), "Nobroker"),
    ]
    assert rows[0].reference == "631012345678"
    assert rows[0].merchant_raw.startswith("UPI-SWIGGY") and "SWIGGY" in rows[0].raw_text


def test_tab_separated_debit_credit_columns():
    rows = parse_statement(SBI_STYLE)
    assert [(r.kind, r.amount_paise, r.date, r.merchant) for r in rows] == [
        ("debit", 12_000, date(2026, 11, 4), "Chai Poi"),
        ("credit", 50_000, date(2026, 11, 5), None),
    ]


def test_single_amount_column_with_dr_cr_or_sign():
    rows = parse_statement(SINGLE_AMOUNT)
    assert [(r.kind, r.amount_paise, r.merchant) for r in rows] == [
        ("debit", 45_000, "Zomato"),
        ("credit", 9_900, None),
        ("not_transaction", None, None),
    ]
    rows = parse_statement(NEGATIVE)
    assert [(r.kind, r.amount_paise, r.merchant) for r in rows] == [
        ("debit", 24_550, "Uber India Systems"),
        ("credit", 5_500_000, None),
    ]


def test_not_a_statement():
    with pytest.raises(StatementError):
        parse_statement("name,phone\nasha,98765\n")


@pytest.mark.parametrize(
    ("narration", "merchant"),
    [
        ("UPI-BLINKIT-BLINKIT.PAYU@HDFCBANK-HDFC0MERUPI-631012345678-UPI", "BLINKIT"),
        ("UPI/631099990000/auto ride/autoraja@ybl/Paytm Payments", "auto ride"),
        ("IMPS-631011223344-RAMESH KUMAR-SBIN0001234-XXXXXXX5566-NA", "RAMESH KUMAR"),
        ("UPI/631000001111//priya.s@okaxis/AXIS", "priya.s@okaxis"),
        ("TRANSFER", None),
    ],
)
def test_merchant_from_narration(narration, merchant):
    assert merchant_from_narration(narration) == merchant
