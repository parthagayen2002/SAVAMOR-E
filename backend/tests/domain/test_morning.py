from app.domain.insights import unverified_numbers
from app.domain.morning import DueBill, morning_text


def text(**kw):
    base = dict(
        has_budget=True,
        safe_paise=61_200,
        deficit_paise=0,
        days_left=12,
        bills_due=[],
        wishlist_ready=0,
    )
    return morning_text(**(base | kw))


def test_safe_amount_and_days_left():
    t = text()
    assert t.title == "☀️ ₹612 is safe to spend today"
    assert t.body == "12 days left in this cycle."
    assert text(days_left=1).body == "1 day left in this cycle."


def test_bills_and_wishlist_replace_the_days_line():
    one = text(bills_due=[DueBill("Rent", 1_200_000)], wishlist_ready=1)
    assert one.body == "Rent (₹12,000) is due today. 1 wishlist item is ready to decide."
    two = text(bills_due=[DueBill("Rent", 1_200_000), DueBill("WiFi", 79_900)], wishlist_ready=2)
    assert two.body == "2 bills are due today: ₹12,799. 2 wishlist items are ready to decide."


def test_over_budget_and_no_budget():
    over = text(safe_paise=0, deficit_paise=250_000)
    assert over.title == "☀️ Nothing extra is safe to spend today"
    assert over.body.startswith("This cycle is ₹2,500 over budget")
    none = text(has_budget=False, safe_paise=None)
    assert none.title == "☀️ Good morning" and "Set a monthly budget" in none.body


def test_every_number_in_the_wording_is_a_fact():
    cases = [
        text(),
        text(bills_due=[DueBill("Rent", 1_200_000)], wishlist_ready=3),
        text(bills_due=[DueBill("A", 100), DueBill("B", 250)]),
        text(safe_paise=0, deficit_paise=99_900),
    ]
    for t in cases:
        assert unverified_numbers(f"{t.title} {t.body}", t.facts) == [], t
