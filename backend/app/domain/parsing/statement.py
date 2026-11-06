"""Bank statement CSV → rows of money in / money out.

Statements differ by bank, so the header row is found by its words (a date column, a
description column, and either debit/credit columns or one amount column with Dr/Cr or a sign),
and the shop is pulled out of the bank's narration codes:

    UPI-SWIGGY-SWIGGY8@YBL-YESB0YBLUPI-631012345678-PAYMENT   → Swiggy
    TO TRANSFER-UPI/DR/631012345678/CHAI POI/YESB/paytmqr/Pay  → Chai Poi
    POS 416021XXXXXX1234 AMAZON PAY INDIA                      → Amazon Pay
    NEFT DR-HDFC0001234-NOBROKER TECHNOLOGIES-NETBANK, MUM-N12 → Nobroker
"""

import csv
import datetime as dt
import io
import re
from dataclasses import dataclass

from app.domain.parsing.amounts import find_date, to_paise
from app.domain.parsing.sms import tidy_merchant

MAX_ROWS = 2_000
HEADER_SEARCH_ROWS = 40


@dataclass(frozen=True)
class StatementRow:
    raw_text: str
    kind: str  # debit | credit | not_transaction
    amount_paise: int | None = None
    date: dt.date | None = None
    merchant: str | None = None
    merchant_raw: str | None = None
    reference: str | None = None
    reason: str | None = None


class StatementError(ValueError):
    """The file isn't a statement we can read (no header row found)."""


_DATE_COL = re.compile(r"^(?:txn |transaction |tran |posting )?date$|^date$", re.I)
_ANY_DATE_COL = re.compile(r"date", re.I)
_DESC_COL = re.compile(r"narration|description|particulars|details|remarks", re.I)
_DEBIT_COL = re.compile(r"withdrawal|debit|^dr\b|paid out|money out", re.I)
_CREDIT_COL = re.compile(r"deposit|credit|^cr\b|paid in|money in", re.I)
_AMOUNT_COL = re.compile(r"^(?:transaction |txn )?amount(?: \(?(?:inr|rs\.?|₹)\)?)?$", re.I)
_TYPE_COL = re.compile(r"^(?:dr ?/ ?cr|cr ?/ ?dr|type|transaction type|txn type)$", re.I)

_GENERIC = re.compile(
    r"^(?:upi|dr|cr|pos|neft(?: dr| cr)?|imps|rtgs|atm|atw|nwd|ecom|to transfer|by transfer|"
    r"payment(?: from .*| to .*)?|pay(?:ment)?|paid|sent|collect|p2[ma]|ib|mb|netbank.*|"
    r"inb|ach|nach|.* bank|bank|ref.*|txn.*|null|na|transfer|"
    r"axis|hdfc|icici|sbi|sbin|kotak|kkbk|yes|yesb|pnb|bob|barb|canara|cnrb|union|ubin|idfc|"
    r"indusind|federal|au|utib|icic|paytm payments.*|airtel payments.*)$",
    re.I,
)
_IFSC = re.compile(r"^[A-Z]{4}0[A-Z0-9]{6}$", re.I)
_CARD = re.compile(r"\b\d{4,6}[x*]{4,}\d{2,4}\b", re.I)
_REF = re.compile(r"(?<!\d)\d{12}(?!\d)")


def _norm(cell: str) -> str:
    return re.sub(r"\s+", " ", cell.replace(".", " ")).strip().lower()


def merchant_from_narration(narration: str) -> str | None:
    """The shop inside a bank narration, or None (e.g. a transfer between own accounts)."""
    text = _CARD.sub(" ", narration)
    if re.match(r"^\s*(?:atw|nwd|atm)\b", text, re.I):
        return "ATM cash"
    text = re.sub(r"^\s*(?:pos|ecom|ecom pur)\s+", "", text, flags=re.I)
    vpa = None
    for token in re.split(r"[/-]", text):
        token = token.strip(" ,.:")
        if not token:
            continue
        if "@" in token:
            vpa = vpa or token
            continue
        if (
            not re.search(r"[a-z]{2}", token, re.I)
            or _IFSC.match(token)
            or _GENERIC.match(token)
            or re.fullmatch(r"[a-z]{1,3}\d+[a-z0-9]*", token, re.I)  # codes like N12345, S1ANBG12
        ):
            continue
        return token
    return vpa


def _find_header(rows: list[list[str]]) -> tuple[int, dict[str, int]]:
    for i, row in enumerate(rows[:HEADER_SEARCH_ROWS]):
        cells = [_norm(c) for c in row]
        cols: dict[str, int] = {}
        for j, c in enumerate(cells):
            if not c:
                continue
            if "date" not in cols and _DATE_COL.search(c):
                cols["date"] = j
            elif "desc" not in cols and _DESC_COL.search(c):
                cols["desc"] = j
            elif "type" not in cols and _TYPE_COL.search(c):  # before debit: "Dr/Cr" isn't one
                cols["type"] = j
            elif "debit" not in cols and _DEBIT_COL.search(c) and "balance" not in c:
                cols["debit"] = j
            elif "credit" not in cols and _CREDIT_COL.search(c) and "balance" not in c:
                cols["credit"] = j
            elif "amount" not in cols and _AMOUNT_COL.search(c):
                cols["amount"] = j
        if "date" not in cols:  # "Value Date" only
            for j, c in enumerate(cells):
                if _ANY_DATE_COL.search(c):
                    cols["date"] = j
                    break
        if "date" in cols and "desc" in cols and ("debit" in cols or "amount" in cols):
            return i, cols
    raise StatementError(
        "Couldn't find the header row. The file needs columns for the date, the description "
        "and the amount (or withdrawal/deposit)."
    )


def _cell(row: list[str], col: int | None) -> str:
    return row[col].strip() if col is not None and col < len(row) else ""


def _money(text: str) -> tuple[int | None, bool]:
    """(paise, negative?) from '1,250.00', '-450', '(450.00)', '450.00 Dr'."""
    t = text.replace("₹", "").replace("INR", "").replace("Rs.", "").strip()
    negative = t.startswith("-") or (t.startswith("(") and t.endswith(")"))
    t = t.strip("()-+ ")
    t = re.sub(r"\s*(dr|cr)\.?$", "", t, flags=re.I)
    return (to_paise(t) if t else None), negative


def parse_statement(content: str) -> list[StatementRow]:
    sample = content[:4096]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    rows = list(csv.reader(io.StringIO(content), dialect))
    start, cols = _find_header(rows)
    out: list[StatementRow] = []
    for row in rows[start + 1 :]:
        if not any(c.strip() for c in row):
            continue
        when = find_date(_cell(row, cols.get("date")))
        if when is None:  # footers, "opening balance", page totals
            continue
        narration = _cell(row, cols.get("desc"))
        raw = " | ".join(c.strip() for c in row if c.strip())
        debit, _ = _money(_cell(row, cols.get("debit")))
        credit, _ = _money(_cell(row, cols.get("credit")))
        if "amount" in cols and debit is None and credit is None:
            amount, negative = _money(_cell(row, cols["amount"]))
            kind_cell = (
                _cell(row, cols.get("type")).lower() + " " + _cell(row, cols["amount"]).lower()
            )
            is_debit = negative or re.search(r"\b(dr|debit|withdrawal)\b", kind_cell)
            if amount is not None:
                debit, credit = (amount, None) if is_debit else (None, amount)
        ref = _REF.search(narration)
        if debit:
            merchant_raw = merchant_from_narration(narration)
            out.append(
                StatementRow(
                    raw_text=raw,
                    kind="debit",
                    amount_paise=debit,
                    date=when,
                    merchant=tidy_merchant(merchant_raw) if merchant_raw else None,
                    merchant_raw=narration or None,
                    reference=ref.group(0) if ref else None,
                )
            )
        elif credit:
            out.append(StatementRow(raw, "credit", credit, when, reason="money_in"))
        else:
            out.append(StatementRow(raw, "not_transaction", date=when, reason="no_amount"))
        if len(out) == MAX_ROWS:
            break
    return out
