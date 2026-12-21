"""Typed shorthand → draft expenses: "chai 20, auto 80 yesterday; lunch 150 at canteen".

Stateless: the app shows the drafts, the user fixes anything, and only then are they saved
(POST /expenses/bulk). Each piece is split off a comma, semicolon or new line. Speech has no
commas, so a piece is cut again at "and", or right after an amount, when both sides read as an
item with an amount and a description ("auto 80 and chai 20", "chai 20 auto 80"). Within a
piece the parser takes out the date words, then the amount, then "at <shop>", and what is left
is the description.
"""

import datetime as dt
import re
from dataclasses import dataclass, field

from app.domain.parsing.amounts import find_date, to_paise
from app.domain.parsing.categorize import guess_category
from app.domain.parsing.spoken import spell_numbers

MAX_ITEMS = 50
WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]

# Commas split items, except inside an amount ("1,250").
_SPLIT = re.compile(r"\s*(?:[;\n]|,(?!\d{2,3}(?:\D|$))|\s\+\s)\s*", re.I)
_REL_DAYS = [
    (re.compile(r"\bday before yesterday\b", re.I), 2),
    (re.compile(r"\b(?:yesterday|yday|last night)\b", re.I), 1),
    (re.compile(r"\b(?:today|tonight|this morning|now)\b", re.I), 0),
]
_DAYS_AGO = re.compile(r"\b(\d{1,2})\s+days?\s+(?:ago|back)\b", re.I)
_WEEKDAY = re.compile(
    r"\b(?:last\s+|on\s+)?(" + "|".join(WEEKDAYS) + r"|mon|tue|wed|thu|fri|sat|sun)\b", re.I
)
_MON = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*"
_DATE_TEXT = re.compile(
    r"\b(?:on\s+)?(?:\d{1,2}[\s-]?" + _MON + r"(?:[\s,-]*\d{2,4})?|" + _MON + r"\s+\d{1,2}|"
    r"\d{1,2}[/-]\d{1,2}(?:[/-]\d{2,4})?)\b",
    re.I,
)
_AMOUNT = re.compile(
    r"(?:(?:₹|rs\.?|inr)\s*(?P<a>\d[\d,]*(?:\.\d{1,2})?)(?P<ak>k)?)|"
    r"(?:\b(?P<b>\d[\d,]*(?:\.\d{1,2})?)(?P<bk>k)?\s*(?:rs\b|rupees?\b|bucks\b|/-|₹))|"
    r"(?:\b(?P<c>\d[\d,]*(?:\.\d{1,2})?)(?P<ck>k)?\b)",
    re.I,
)
_TIME = re.compile(r"\b(?:at\s+)?\d{1,2}(?::\d{2})?\s*(?:am|pm)\b", re.I)
_SHOP = re.compile(r"\b(?:at|from|@)\s+([a-z0-9][a-z0-9&'. -]{1,40})$", re.I)
_FILLER = re.compile(
    r"\b(?:i|spent|paid|pay|bought|for|on|of|the|a|an|rs|rupees?|inr|got|my)\b", re.I
)
# One word of speech: an amount ("20", "₹20", "1,200", "2k"), or a currency word after one.
_NUMBER_WORD = re.compile(r"^(?:₹|rs\.?)?\d[\d,]*(?:\.\d{1,2})?k?$", re.I)
_CURRENCY_WORD = re.compile(r"^(?:rupees?|rs\.?|inr|bucks|/-|₹)$", re.I)


@dataclass(frozen=True)
class NaturalDraft:
    text: str
    amount_paise: int | None
    date: dt.date
    description: str | None
    merchant: str | None
    category: str | None  # a system category name guessed from the words
    problems: list[str] = field(default_factory=list)

    @property
    def confidence(self) -> float:
        score = 0.6 * (self.amount_paise is not None) + 0.3 * (self.category is not None)
        return round(score + 0.1 * (self.description is not None or self.merchant is not None), 2)


def _take_date(text: str, today: dt.date) -> tuple[str, dt.date, list[str]]:
    for pattern, days in _REL_DAYS:
        if m := pattern.search(text):
            return text[: m.start()] + text[m.end() :], today - dt.timedelta(days=days), []
    if m := _DAYS_AGO.search(text):
        return text[: m.start()] + text[m.end() :], today - dt.timedelta(days=int(m.group(1))), []
    if m := _DATE_TEXT.search(text):
        found = find_date(m.group(0), today) or _month_first(m.group(0), today)
        if found:
            rest = text[: m.start()] + text[m.end() :]
            if found > today:
                return rest, today, ["That date is in the future, so today is used."]
            return rest, found, []
    if m := _WEEKDAY.search(text):
        name = m.group(1).lower()[:3]
        target = [w[:3] for w in WEEKDAYS].index(name)
        back = (today.weekday() - target) % 7
        if m.group(0).lower().startswith("last") and back == 0:
            back = 7
        return text[: m.start()] + text[m.end() :], today - dt.timedelta(days=back), []
    return text, today, []


def _month_first(text: str, today: dt.date) -> dt.date | None:
    """'nov 3' → the latest 3 Nov not after today."""
    m = re.search(_MON.replace("(?:", "(") + r"\s+(\d{1,2})", text, re.I)
    if not m:
        return None
    return find_date(f"{m.group(2)} {m.group(1)}", today)


def _take_amount(text: str, marked_only: bool = False) -> tuple[str, int | None]:
    """A number marked as money ("₹120", "120 rs") wins; otherwise the last bare number, since
    people write the price last ("2 samosa 30")."""
    marked = bare = None
    for m in _AMOUNT.finditer(text):
        if m.group("a") or m.group("b"):
            marked = marked or m
        else:
            bare = m
    m = marked if marked_only else marked or bare
    if m is None:
        return text, None
    g = "a" if m.group("a") else "b" if m.group("b") else "c"
    paise = to_paise(m.group(g))
    if paise is not None and m.group(g + "k"):
        paise *= 1000
    return text[: m.start()] + " " + text[m.end() :], paise


def _clean(text: str) -> str | None:
    words = _FILLER.sub(" ", text)
    words = re.sub(r"[^\w&'. -]+", " ", words)
    words = re.sub(r"\s+", " ", words).strip(" .-")
    return words or None


def _is_item(text: str, today: dt.date) -> bool:
    """Whether `text` alone reads as a purchase: an amount and some description left over."""
    rest, paise = _take_amount(_TIME.sub(" ", text), marked_only=True)
    rest, _, _ = _take_date(rest, today)
    if paise is None:
        rest, paise = _take_amount(rest)
    return paise is not None and _clean(rest) is not None


def _cut_at_and(piece: str, today: dt.date) -> list[str]:
    words = piece.split()
    for i, word in enumerate(words):
        if word.lower() == "and":
            left, right = " ".join(words[:i]), " ".join(words[i + 1 :])
            if _is_item(left, today) and _is_item(right, today):
                return [left, *_cut_at_and(right, today)]
    return [piece]


def _cut_after_amounts(piece: str, today: dt.date) -> list[str]:
    words = piece.split()
    for i, word in enumerate(words):
        if not _NUMBER_WORD.match(word):
            continue
        j = i + 1
        while j < len(words) and _CURRENCY_WORD.match(words[j]):
            j += 1
        left, right = " ".join(words[:j]), " ".join(words[j:])
        if right and _is_item(left, today) and _is_item(right, today):
            return [left, *_cut_after_amounts(right, today)]
    return [piece]


def _split_spoken(piece: str, today: dt.date) -> list[str]:
    """Items said in one breath: cut at "and" first, then right after an amount (and its "rupees").
    A cut stands only if both sides are items, so "bread and butter 60", "2 samosa 30" and
    "chai 20 on 3 nov" stay whole."""
    return [p for part in _cut_at_and(piece, today) for p in _cut_after_amounts(part, today)]


def parse_natural(text: str, today: dt.date) -> list[NaturalDraft]:
    """Every piece of `text` that looks like a purchase, as a draft (at most 50)."""
    drafts = []
    # Spoken amounts first ("two hundred and fifty"), before "and" or commas can split them.
    pieces = [
        p
        for chunk in _SPLIT.split(spell_numbers(text).strip())
        for p in _split_spoken(chunk, today)
    ]
    for piece in pieces:
        piece = piece.strip()
        if not piece:
            continue
        # Money marked with ₹/rs first ("rs 12 nov 2" is ₹12 on 2 Nov), then the date words,
        # then a bare number.
        rest, paise = _take_amount(_TIME.sub(" ", piece), marked_only=True)
        rest, day, problems = _take_date(rest, today)
        if paise is None:
            rest, paise = _take_amount(rest)
        if paise is None:
            problems = [*problems, "No amount found."]
        rest = re.sub(r"\s+", " ", rest).strip()
        merchant = None
        if m := _SHOP.search(rest):
            merchant = _clean(m.group(1))
            rest = rest[: m.start()]
        description = _clean(rest)
        if merchant:
            merchant = merchant[:1].upper() + merchant[1:]
        drafts.append(
            NaturalDraft(
                text=piece,
                amount_paise=paise,
                date=day,
                description=description,
                merchant=merchant,
                category=guess_category(merchant, description, piece),
                problems=problems,
            )
        )
        if len(drafts) == MAX_ITEMS:
            break
    return drafts
