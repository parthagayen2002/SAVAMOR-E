"""Amounts and dates as Indians write them: "1,250.50", "Rs.99", "05/11/26" (day first),
"05-Nov-26", "05Nov26", "5 Nov 2026", "2026-11-05"."""

import re
from datetime import date
from decimal import Decimal, InvalidOperation

MONTHS = {
    m: i
    for i, m in enumerate(
        ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"],
        start=1,
    )
}
MAX_PAISE = 10_000_000_000

_MON = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*"
_DATE_PATTERNS = [
    # 05Nov26, 05-Nov-26, 5 Nov 2026, 05-NOV-2026
    (
        "dmy_name",
        re.compile(r"(?<!\d)(\d{1,2})[\s-]?" + _MON + r"[\s,-]*(\d{4}|\d{2})(?![\d:])", re.I),
    ),
    # 2026-11-05 or 2026:11:05 (optionally followed by a time)
    ("ymd", re.compile(r"(?<!\d)(\d{4})[-:](\d{1,2})[-:](\d{1,2})(?!\d)")),
    # 05/11/26, 05-11-2026, 05.11.26 (day first, the Indian way)
    ("dmy", re.compile(r"(?<![\d/.-])(\d{1,2})[/.-](\d{1,2})[/.-](\d{4}|\d{2})(?![\d/])")),
    # 05 Nov (no year: the latest such day not after the reference date)
    ("dm_name", re.compile(r"(?<!\d)(\d{1,2})[\s-]?" + _MON + r"(?![a-z])", re.I)),
]


def to_paise(text: str) -> int | None:
    """'1,250.50' → 125050. None if it isn't a positive, sane amount."""
    try:
        value = Decimal(text.replace(",", "").strip())
    except InvalidOperation:
        return None
    paise = int((value * 100).to_integral_value())
    return paise if 0 < paise <= MAX_PAISE else None


def _year(y: str) -> int:
    return int(y) + 2000 if len(y) == 2 else int(y)


def _safe(y: int, m: int, d: int) -> date | None:
    try:
        return date(y, m, d)
    except ValueError:
        return None


def find_date(text: str, reference: date | None = None) -> date | None:
    """The first real calendar date written in the text, or None. A date without a year
    ("05 Nov") needs `reference` (usually today) to pick the year."""
    for kind, pattern in _DATE_PATTERNS:
        for m in pattern.finditer(text):
            if kind == "dm_name":
                if reference is None:
                    continue
                month, day = MONTHS[m.group(2).lower()[:3]], int(m.group(1))
                found = _safe(reference.year, month, day)
                if found and found > reference:
                    found = _safe(reference.year - 1, month, day)
            elif kind == "dmy_name":
                found = _safe(_year(m.group(3)), MONTHS[m.group(2).lower()[:3]], int(m.group(1)))
            elif kind == "ymd":
                found = _safe(int(m.group(1)), int(m.group(2)), int(m.group(3)))
            else:
                found = _safe(_year(m.group(3)), int(m.group(2)), int(m.group(1)))
            if found and 2000 <= found.year <= 2099:
                return found
    return None
