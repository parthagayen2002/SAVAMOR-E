"""A photographed bill's text → one expense: the amount paid, the shop and the date (D34).

The phone reads the photo (OCR) and sends only the text. That text is noisy, so every guess here
is shown for checking before anything is saved. When no total line is found the amount is left
empty for the person to fill in, never guessed from the biggest number on the bill (a GSTIN,
phone or bill number would win).
"""

import datetime as dt
import re
from dataclasses import dataclass

from app.domain.parsing.amounts import find_date, to_paise
from app.domain.parsing.sms import tidy_merchant

# Lines that name the amount actually paid. When several match, the last one wins: bills list
# "Grand Total", then a round-off, then "Net Amount".
_FINAL = re.compile(
    r"\b(?:net\s*(?:amount|amt|payable|total)|(?:amount|amt)\s*payable|total\s*payable"
    r"|payable\s*amount|grand\s*total|bill\s*(?:amount|amt)|amount\s*due|to\s*pay)\b"
)
_TOTAL = re.compile(r"\btotal\b")
# "Total" lines that are not the amount paid.
_NOT_TOTAL = re.compile(
    r"subtotal|\b(?:sub|qty|quantity|items?|sav(?:ed|ings?)|tax|gst|cgst|sgst|igst|vat"
    r"|disc(?:ount)?|cess)\b"
)
_MONEY = re.compile(r"(?<!\d)(?:\d{1,3}(?:,\d{2,3})+|\d+)(?:\.\d{1,2})?(?![\d%])")
_ONLY_MONEY = re.compile(r"^(?:₹|rs\.?|inr)?\s*[\d,]+(?:\.\d{1,2})?\s*(?:/-)?$", re.I)
# Top-of-bill lines that are not the shop's name.
_HEADING = re.compile(
    r"\b(?:tax\s*invoice|invoice|receipt|cash\s*memo|bill|gstin|gst|fssai|ph|phone|mob(?:ile)?"
    r"|tel|date|time|table|kot|order|original|duplicate|copy|welcome|estimate|token|cashier"
    r"|counter|total)\b"
)
_SHOP_LINES = 6
_OLDEST_DAYS = 366


@dataclass(frozen=True)
class ParsedBill:
    """Same fields as a parsed SMS, so the import review stores it the same way."""

    amount_paise: int | None = None
    date: dt.date | None = None
    merchant: str | None = None  # tidied for display: "Chai Point"
    merchant_raw: str | None = None  # the line as read
    confidence: float = 0.0
    kind: str = "debit"  # a bill is always money spent
    reason: str | None = None
    account: str | None = None
    reference: str | None = None


def _label(line: str) -> str:
    """Lower case, with OCR's zero-for-O mix-up undone ("T0TAL"), for matching words only."""
    return line.lower().replace("0", "o")


def _last_amount(line: str) -> int | None:
    amounts = [to_paise(m.group(0)) for m in _MONEY.finditer(line)]
    amounts = [a for a in amounts if a is not None]
    return amounts[-1] if amounts else None


def _total(lines: list[str]) -> tuple[int | None, float]:
    best: tuple[int, int, int] | None = None  # (strength, position, paise)
    for i, line in enumerate(lines):
        label = _label(line)
        if _FINAL.search(label):
            strength = 2
        elif _TOTAL.search(label) and not _NOT_TOTAL.search(label):
            strength = 1
        else:
            continue
        paise = _last_amount(line)
        if paise is None and i + 1 < len(lines) and _ONLY_MONEY.match(lines[i + 1]):
            paise = _last_amount(lines[i + 1])  # the amount was read onto the next line
        if paise is not None and (best is None or (strength, i) >= best[:2]):
            best = (strength, i, paise)
    if best is None:
        return None, 0.0
    return best[2], 0.7 if best[0] == 2 else 0.5


def _shop(lines: list[str]) -> tuple[str, str] | None:
    """(the line as read, the line without OCR's stray symbols) for the first name-like line."""
    for line in lines[:_SHOP_LINES]:
        text = re.sub(r"\s+", " ", re.sub(r"[^\w\s&'.-]", " ", line)).strip(" .-")
        letters = sum(c.isalpha() for c in text)
        visible = sum(not c.isspace() for c in text)
        if letters < 3 or letters / visible < 0.6 or _HEADING.search(_label(text)):
            continue
        return line, text
    return None


def _date(text: str, today: dt.date) -> dt.date | None:
    found = find_date(text, today)
    if found is None or not (today - dt.timedelta(days=_OLDEST_DAYS) <= found <= today):
        return None  # a misread: bills are photographed soon after paying
    return found


def parse_bill(text: str, today: dt.date) -> ParsedBill:
    lines = [line.strip() for line in text.replace("\r\n", "\n").split("\n") if line.strip()]
    amount, confidence = _total(lines)
    shop = _shop(lines)
    return ParsedBill(
        amount_paise=amount,
        date=_date(text, today),
        merchant=(tidy_merchant(shop[1])[:60] or None) if shop else None,
        merchant_raw=shop[0][:200] if shop else None,
        confidence=confidence,
    )
