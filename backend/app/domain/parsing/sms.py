"""Bank and UPI SMS → a draft expense (D7: no READ_SMS; messages are pasted or shared, and
every draft is confirmed by the user before it is saved).

Indian banks word their alerts differently ("Sent Rs.250 … To SWIGGY", "debited by 120.0 …
trf to CHAI POINT", "INR 340.00 debited … UPI/P2M/…/UBER INDIA"), so the parser looks for the
pieces separately (direction, amount, date, shop, account, reference) rather than matching
whole templates. What it can't find stays empty and lowers the confidence; the review screen
asks the user to fill it in. Messages that are not money leaving the account (OTPs, offers,
failed payments, bill reminders, credits) are recognised and kept out of the expenses.
"""

import datetime as dt
import re
from dataclasses import dataclass
from typing import Literal

from app.domain.parsing.amounts import find_date, to_paise

Kind = Literal["debit", "credit", "not_transaction"]
Channel = Literal["upi", "card", "atm", "netbanking", "wallet", "other"]


@dataclass(frozen=True)
class ParsedSms:
    kind: Kind
    amount_paise: int | None = None
    date: dt.date | None = None
    merchant: str | None = None  # tidied for display: "Swiggy", "Chai Point"
    merchant_raw: str | None = None  # as written in the SMS
    account: str | None = None  # last digits only, e.g. "1234"
    reference: str | None = None  # UPI / bank reference, used to spot duplicates
    channel: Channel = "other"
    confidence: float = 0.0
    reason: str | None = None  # why it is not a transaction: otp, failed, reminder, …


_NUM = r"([0-9][0-9,]*(?:\.[0-9]{1,2})?)"
_AMOUNT = re.compile(r"(?:rs\.?|inr|₹)\s*:?\s*" + _NUM, re.IGNORECASE)
_AMOUNT_BARE = re.compile(r"\b(?:debited|credited|spent|paid)\s+(?:by|for|with|of)\s+" + _NUM, re.I)
_NOT_THE_AMOUNT = re.compile(
    r"(bal|balance|limit|lmt|avl|avbl|available|due|o/s|outstanding)\W*$", re.I
)

_DEBIT = re.compile(
    r"\b(debited|spent|sent|paid|withdrawn|withdrawal|purchase|txn of|transaction of|"
    r"used for|using your|deducted|charged|debit|dr)\b",
    re.I,
)
_CREDIT = re.compile(r"\b(credited|received|deposited|refund(?:ed)?|reversed|reversal)\b", re.I)

_SKIP: list[tuple[str, re.Pattern]] = [
    ("otp", re.compile(r"\botp\b|one[- ]time password|verification code|\bcode is\b", re.I)),
    ("failed", re.compile(r"\b(failed|declined|unsuccessful|could not be processed)\b", re.I)),
    ("request", re.compile(r"\brequested\b|collect request|has requested money", re.I)),
    (
        "reminder",
        re.compile(
            r"\b(is due|due on|due by|due date|minimum amount due|total amount due|"
            r"statement (?:for|is generated)|bill (?:of|for) .* is generated|will be debited|"
            r"auto-?debit .* scheduled|mandate)\b",
            re.I,
        ),
    ),
    (
        "offer",
        re.compile(
            r"pre-?approved|\boffer\b|apply now|\bloan\b|limit (?:increase|enhance)|"
            r"congratulations|\bwin\b|\bvoucher\b|click (?:here|on)|t&c",
            re.I,
        ),
    ),
]

# "A/C *1234", "A/cX1234", "Acct XX123", "Card ending 4321", "Account 1234XXXX5678",
# "OneCard xx1122"
_ACCOUNT = re.compile(
    r"(?:(?<![a-z])(?:a/?c|acct|account|ac)|card)"
    r"\s*(?:no\.?|number|ending(?:\s+(?:with|in))?)?\s*[:.]?\s*(?:\d{0,6}[x*]+)?(\d{3,6})\b",
    re.I,
)
_REFERENCE = re.compile(
    r"(?:upi(?:\s*ref)?(?:\s*no)?|ref(?:erence)?(?:\s*no)?|refno|rrn|txn\s*id|utr)"
    r"[\s.:#-]*([0-9]{6,})",
    re.I,
)
_REFERENCE_BARE = re.compile(r"(?<![\d.,])\d{12}(?![\d.,])")

# Where a shop name ends: the next keyword, a "(", or punctuation followed by a space.
_STOP = (
    r"(?=\s+(?:on|ref|refno|upi|via|from|using|avl|avbl|bal|txn|thru|through|by|for|info|"
    r"not you|towards|dated|is|has|was|and|in)\b|\s*\(|[.;,]\s|[.;,]?$|\s+\d{2}[-/])"
)
_NAME = r"([A-Za-z0-9@&'._ /-]{2,60}?)"
_REF_PREFIX = r"(?:upi[/-])?(?:p2[ma][/-])?(?:\d{6,}[/-])?"
_MERCHANT_DEBIT = [
    # Axis / Canara: "UPI/P2M/631077778888/UBER INDIA"
    re.compile(
        r"upi/p2[ma]/\d+/([^/]+?)"
        r"(?=/|[.;,]\s|\s+(?:not you|avl|total|bal|info|ref)\b|\s+-|\s*$)",
        re.I,
    ),
    # ICICI: "…; ZOMATO credited"
    re.compile(r";\s*" + _NAME + r"\s+credited", re.I),
    # Axis cards put the shop on its own line after the time: "20:10:05 IST Netflix Avl Limit"
    # (IST is required, so other banks' "10:20:33 by Mob Bk ref …" is not read as a shop)
    re.compile(r"\d{1,2}:\d{2}(?::\d{2})?\s*ist\s+([A-Za-z][A-Za-z0-9&'._ -]{1,40}?)\s+avl", re.I),
    re.compile(r"\bat\s+" + _NAME + _STOP, re.I),
    re.compile(r"\btowards\s+" + _REF_PREFIX + _NAME + _STOP, re.I),
    re.compile(
        r"\b(?:trf\s+to|transfer(?:red)?\s+to|paid\s+to|sent\s+to|to\s+vpa|to)\s+" + _NAME + _STOP,
        re.I,
    ),
    re.compile(r"\binfo[:\s-]+" + _REF_PREFIX + _NAME + _STOP, re.I),
    re.compile(r"\bfor\s+" + _NAME + _STOP, re.I),
    re.compile(r"\bon\s+(?!\d)" + _NAME + _STOP, re.I),
]
_MERCHANT_CREDIT = [
    re.compile(r"\b(?:from|by)\s+(?:vpa\s+)?" + _NAME + _STOP, re.I),
]
_NOT_A_NAME = re.compile(
    r"^(?:a/?c|ac\b|acct|account|your|you|the|card|bank|beneficiary|xx|x+\d|\*|upi\b|"
    r"rs\.?\b|inr\b|neft\b|imps\b|date\b|\d+$)",
    re.I,
)
# Payment-gateway words in UPI ids ("zepto.payu@hdfcbank" → "Zepto")
_GATEWAY_WORDS = {
    "payu",
    "rzp",
    "razorpay",
    "paytm",
    "pay",
    "upi",
    "merchant",
    "online",
    "pg",
    "cf",
    "cashfree",
    "billdesk",
    "bd",
    "phonepe",
    "gpay",
    "ybl",
    "ibl",
    "axl",
    "mer",
    "in",
}
_MASKED = re.compile(r"\b\d*[x*]{2,}\d*\b", re.I)
_COMPANY_SUFFIX = re.compile(
    r"\s+(?:pvt\.?|private)?\s*(?:ltd\.?|limited)$|\s+(?:india|technologies|tech)$", re.I
)


def split_messages(text: str) -> list[str]:
    """Several pasted SMS → one string each. Messages are separated by a blank line."""
    parts = re.split(r"\n\s*\n", text.replace("\r\n", "\n"))
    return [p.strip() for p in parts if p.strip()]


def tidy_merchant(raw: str) -> str:
    """'SWIGGY' → 'Swiggy', 'auto.driver@ybl' → 'Auto Driver', 'ZOMATO PVT LTD' → 'Zomato'."""
    name = raw.strip(" .,-:/*")
    if "@" in name:  # a UPI id: keep the readable part before the bank handle
        words = re.split(r"[._-]+", name.split("@")[0])
        kept = [w for w in words if w and not w.isdigit() and w.lower() not in _GATEWAY_WORDS]
        name = " ".join(kept) or words[0]
    name = _MASKED.sub("", name).strip()
    for _ in range(2):
        name = _COMPANY_SUFFIX.sub("", name).strip()
    if name.isupper() or name.islower():
        name = " ".join(w.capitalize() if len(w) > 2 or w.isalpha() else w for w in name.split())
    return re.sub(r"\s+", " ", name)


def _amount(text: str) -> int | None:
    for m in _AMOUNT.finditer(text):
        if _NOT_THE_AMOUNT.search(text[max(0, m.start() - 25) : m.start()]):
            continue
        return to_paise(m.group(1))
    m = _AMOUNT_BARE.search(text)
    return to_paise(m.group(1)) if m else None


def _merchant(text: str, kind: Kind) -> str | None:
    for pattern in _MERCHANT_DEBIT if kind == "debit" else _MERCHANT_CREDIT:
        for m in pattern.finditer(text):
            candidate = m.group(1).strip(" .,-:/")
            if len(candidate) >= 2 and not _NOT_A_NAME.match(candidate):
                return candidate
    return None


def _channel(lower: str) -> Channel:
    if "atm" in lower.split() or re.search(r"\batm\b|withdrawn|cash withdrawal", lower):
        return "atm"
    if re.search(r"\bupi\b|@[a-z]{2,}|\bvpa\b", lower):
        return "upi"
    if re.search(r"\bcard\b", lower):
        return "card"
    if re.search(r"\b(neft|imps|rtgs|net ?banking)\b", lower):
        return "netbanking"
    if re.search(r"wallet|paytm balance|amazon pay balance", lower):
        return "wallet"
    return "other"


def parse_sms(message: str, received: dt.date | None = None) -> ParsedSms:
    """One SMS → what it says. `received` is used when the message itself has no date."""
    text = re.sub(r"\s+", " ", message).strip()
    lower = text.lower()

    debit = _DEBIT.search(text)
    credit = _CREDIT.search(text)
    for reason, pattern in _SKIP:
        if pattern.search(text) and not (reason == "offer" and (debit or credit)):
            return ParsedSms("not_transaction", reason=reason)
    if re.search(r"\b(refund|reversed|reversal)\b", lower):
        kind: Kind = "credit"
    elif debit and (not credit or debit.start() < credit.start()):
        kind = "debit"
    elif credit:
        kind = "credit"
    else:
        return ParsedSms("not_transaction", reason="no_transaction_words")

    # Even without an amount, read everything else: the review screen then only asks for it.
    amount = _amount(text)
    found_date = find_date(text, received)
    raw = _merchant(text, kind)
    channel = _channel(lower)
    if raw is None and channel == "atm" and kind == "debit":
        raw = "ATM cash"
    account = _ACCOUNT.search(text)
    ref = _REFERENCE.search(text) or _REFERENCE_BARE.search(text)
    reference = (ref.group(1) if ref and ref.groups() else ref.group(0)) if ref else None

    confidence = (
        0.4 * (amount is not None) + 0.25 * (raw is not None) + 0.2 * (found_date is not None)
    )
    confidence += 0.1 * (account is not None) + 0.05 * (reference is not None)
    return ParsedSms(
        kind=kind,
        amount_paise=amount,
        date=found_date or received,
        merchant=tidy_merchant(raw) if raw else None,
        merchant_raw=raw,
        account=account.group(1)[-4:] if account else None,
        reference=reference,
        channel=channel,
        confidence=round(min(confidence, 1.0), 2),
        reason=None if amount is not None else "no_amount",
    )
