"""The SMS parser against the real-format corpus (tests/data/sms_corpus.py)."""

import pytest

from app.domain.parsing.sms import parse_sms, split_messages, tidy_merchant
from tests.data.sms_corpus import CORPUS, RECEIVED


def test_corpus_is_big_enough_and_varied():
    assert len(CORPUS) >= 50
    kinds = {c["expect"]["kind"] for c in CORPUS}
    assert kinds == {"debit", "credit", "not_transaction"}
    assert sum(c["expect"]["kind"] == "debit" for c in CORPUS) >= 40


@pytest.mark.parametrize("case", CORPUS, ids=[f"{i:02d}-{c['bank']}" for i, c in enumerate(CORPUS)])
def test_reads_each_message_like_a_person_would(case):
    got = parse_sms(case["text"], RECEIVED)
    want = case["expect"]
    assert got.kind == want["kind"], got
    if "reason" in want:
        assert got.reason == want["reason"]
    if want["kind"] == "not_transaction":
        assert got.amount_paise is None
        return
    assert got.amount_paise == want["amount"]
    assert got.date == want["date"]
    if want["kind"] == "debit" and "merchant" in want:
        assert got.merchant == want["merchant"], got
    if "account" in want:
        assert got.account == want["account"]


def test_confidence_reflects_what_was_found():
    full = parse_sms(CORPUS[0]["text"], RECEIVED)
    bare = parse_sms("Rs 100 debited.", RECEIVED)
    assert full.confidence >= 0.9 > bare.confidence
    assert bare.date == RECEIVED and bare.merchant is None


def test_split_pasted_messages_on_blank_lines():
    text = "Sent Rs.10\nTo A\n\nSent Rs.20\nTo B\n\n\n  \nSent Rs.30"
    assert split_messages(text) == ["Sent Rs.10\nTo A", "Sent Rs.20\nTo B", "Sent Rs.30"]


def test_tidy_merchant():
    assert tidy_merchant("SWIGGY") == "Swiggy"
    assert tidy_merchant("ZOMATO PVT LTD") == "Zomato"
    assert tidy_merchant("zepto.payu@hdfcbank") == "Zepto"
    assert tidy_merchant("priya.s@okaxis") == "Priya S"
    assert tidy_merchant("Third Wave Coffee") == "Third Wave Coffee"


def test_without_an_amount_the_rest_is_still_read():
    got = parse_sms("Your A/c XX1234 is debited towards PRINTO XEROX. Avl Bal INR 300", RECEIVED)
    assert (got.kind, got.reason, got.amount_paise) == ("debit", "no_amount", None)
    assert (got.merchant, got.account, got.date) == ("Printo Xerox", "1234", RECEIVED)
    assert got.confidence < 0.5
