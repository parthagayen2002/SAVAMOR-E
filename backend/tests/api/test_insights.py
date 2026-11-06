"""GET /insights (Phase 3C): unusual spending, category limits, trends, and the "Why?" sources.
Frozen at Wed 4 Nov 2026 12:00 IST; cycle 1–30 Nov."""

from datetime import date

from app.domain.insights import SEVERITY_RANK, unverified_numbers
from tests.api.test_forecast import seed
from tests.conftest import FOOD, TRANSPORT

TODAY = date(2026, 11, 4)


def buy(api, amount, day: date, category=FOOD, merchant=None, kind="variable"):
    return api.ok(
        "POST",
        "/expenses",
        201,
        json={
            "amount_paise": amount,
            "category_id": category,
            "spent_on": day.isoformat(),
            "merchant": merchant,
            "kind": kind,
        },
    )


def move_to(api, clock, day: date):
    clock.advance(days=(day - TODAY).days)
    api.relogin()


def insights(api, **params):
    q = "&".join(f"{k}={str(v).lower()}" for k, v in params.items())
    return api.ok("GET", "/insights" + (f"?{q}" if q else ""))


def test_requires_login(client):
    assert client.get("/api/v1/insights").status_code == 401


def test_nothing_to_say_for_a_new_user(alice):
    r = insights(alice)
    assert r["insights"] == [] and r["dismissed_count"] == 0
    assert (r["cycle_start"], r["cycle_end"], r["today"]) == (
        "2026-11-01",
        "2026-11-30",
        "2026-11-04",
    )
    assert "3×" in r["method"]


def test_unusual_purchase_with_its_source(alice):
    for i in range(10):  # ₹18–22 chai, 20–29 Oct
        buy(alice, 2_000 + (i % 3 - 1) * 200, date(2026, 10, 20 + i), merchant="Chai Point")
    big = buy(alice, 150_000, date(2026, 11, 3), merchant="Chai Point")
    old_big = date(2026, 10, 30)  # unusual too, but last cycle: not shown
    buy(alice, 150_000, old_big, merchant="Chai Point")

    [card] = insights(alice)["insights"]
    assert card["type"] == "anomaly" and card["severity"] == "warn"
    assert card["title"] == "Unusual: ₹1,500 at Chai Point"
    assert card["body"] == (
        "₹1,500 on 3 Nov is 75× your usual Chai Point spend (usually ₹20, last 90 days)."
    )
    assert card["facts"]["basis"] == "merchant"
    assert card["category"] == {"id": FOOD, "name": "Food"}
    assert [s["id"] for s in card["sources"]] == [big["id"]] and card["sources_total"] == 1
    assert card["sources_label"] == "The purchase" and card["body_source"] == "template"
    assert unverified_numbers(card["title"] + " " + card["body"], card["facts"]) == []


def test_over_a_category_limit_comes_first(alice):
    alice.ok(
        "PUT",
        "/budget-plans",
        json={
            "budget_paise": 2_000_000,
            "category_limits": [{"category_id": FOOD, "limit_paise": 100_000}],
        },
    )
    small = buy(alice, 50_000, date(2026, 11, 1))
    large = buy(alice, 100_000, date(2026, 11, 2))
    [card] = insights(alice)["insights"]
    assert card["type"] == "category_overrun" and card["severity"] == "alert"
    assert card["title"] == "Food is over its limit"
    assert card["body"] == (
        "₹1,500 spent against a ₹1,000 limit: ₹500 over, with 27 days left in the cycle."
    )
    assert [s["id"] for s in card["sources"]] == [large["id"], small["id"]]  # biggest first
    assert card["sources_label"] == "Food this cycle"


def test_on_pace_to_pass_a_limit_with_a_what_if(alice, clock):
    alice.ok(
        "PUT",
        "/budget-plans",
        json={
            "budget_paise": 2_000_000,
            "category_limits": [{"category_id": TRANSPORT, "limit_paise": 300_000}],
        },
    )
    move_to(alice, clock, date(2026, 11, 10))
    for d in range(2, 6):
        buy(alice, 50_000, date(2026, 11, d), category=TRANSPORT)
    [card] = insights(alice)["insights"]
    # ₹2,000 over 9 complete days ≈ ₹222 a day → ₹2,000 + 20 × ₹222 by 30 Nov.
    assert card["title"] == "Transport is on pace to pass its limit"
    assert card["facts"]["per_day"] == "₹222" and card["facts"]["projected"] == "₹6,444"
    assert card["counterfactual"]["text"] == (
        "Staying within the limit leaves ₹48 a day for Transport for the 21 days left."
    )

    # Fewer than 3 purchases is not "a pace".
    alice.ok("DELETE", f"/expenses/{card['sources'][0]['id']}", 204)
    alice.ok("DELETE", f"/expenses/{card['sources'][1]['id']}", 204)
    assert insights(alice)["insights"] == []


def test_trends_against_the_same_day_last_cycle(alice, clock):
    for d in (2, 4, 6, 8):
        buy(alice, 50_000, date(2026, 10, d))  # Food: ₹2,000 by day 10 of October
        buy(alice, 40_000, date(2026, 10, d), category=TRANSPORT)  # ₹1,600 → ₹400
    buy(alice, 999_900, date(2026, 10, 25))  # after day 10 of October: not compared
    for d in (2, 4):
        buy(alice, 100_000, date(2026, 11, d))
    buy(alice, 40_000, date(2026, 11, 3), category=TRANSPORT)
    assert insights(alice)["insights"] == []  # day 4: too early to call a trend

    move_to(alice, clock, date(2026, 11, 10))
    for d in (6, 8):
        buy(alice, 100_000, date(2026, 11, d))  # Food: ₹4,000 by day 10 of November
    up, down = insights(alice)["insights"]
    assert up["title"] == "Food is up ₹2,000" and up["severity"] == "warn"
    assert up["body"] == (
        "₹4,000 on Food by day 10 of this cycle, against ₹2,000 by the same day last cycle "
        "(100% more)."
    )
    assert up["counterfactual"]["text"] == (
        "At last cycle's pace you'd have ₹2,000 more left: about ₹95 a day more for the "
        "21 days left."
    )
    assert up["sources_total"] == 4 and up["category"]["name"] == "Food"
    assert down["title"] == "Transport is down ₹1,200" and down["severity"] == "good"
    assert down["counterfactual"] is None


def test_dismiss_hides_it_and_restore_brings_it_back(alice, bob):
    alice.ok(
        "PUT",
        "/budget-plans",
        json={
            "budget_paise": 2_000_000,
            "category_limits": [{"category_id": FOOD, "limit_paise": 100}],
        },
    )
    buy(alice, 50_000, date(2026, 11, 1))
    [card] = insights(alice)["insights"]

    assert bob.post(f"/insights/{card['id']}/dismiss").status_code == 404  # not bob's
    assert alice.post("/insights/not-a-real-id/dismiss").status_code == 404
    assert alice.post(f"/insights/{card['id']}/dismiss").status_code == 204
    assert alice.post(f"/insights/{card['id']}/dismiss").status_code == 204  # idempotent

    r = insights(alice)
    assert r["insights"] == [] and r["dismissed_count"] == 1
    [hidden] = insights(alice, include_dismissed=True)["insights"]
    assert hidden["id"] == card["id"] and hidden["dismissed"] is True

    # The same finding keeps the same id, so it stays hidden as data changes.
    buy(alice, 10_000, date(2026, 11, 2))
    assert insights(alice)["insights"] == []

    assert alice.ok("DELETE", "/insights/dismissals") == {"restored": 1}
    assert len(insights(alice)["insights"]) == 1


def test_demo_data_every_sentence_is_backed_by_its_facts(alice, clock):
    move_to(alice, clock, date(2026, 11, 20))
    seed(alice, months=4, seed=3)
    r = insights(alice)
    cards = r["insights"]
    assert cards, "the demo month should have something to say"
    assert [SEVERITY_RANK[c["severity"]] for c in cards] == sorted(
        SEVERITY_RANK[c["severity"]] for c in cards
    )
    assert sum(c["type"] == "anomaly" for c in cards) <= 3
    for c in cards:
        assert unverified_numbers(c["title"] + " " + c["body"], c["facts"]) == [], c
        if c["counterfactual"]:
            cf = c["counterfactual"]
            assert unverified_numbers(cf["text"], cf["facts"]) == [], cf
        assert len(c["sources"]) <= 30 and c["sources_total"] >= len(c["sources"])
        assert all(s["local_date"] <= "2026-11-20" for s in c["sources"])

    # Wiping the demo data clears its dismissals.
    alice.post(f"/insights/{cards[0]['id']}/dismiss")
    alice.ok("DELETE", "/demo/data")
    assert alice.ok("DELETE", "/insights/dismissals") == {"restored": 0}


def test_users_only_see_their_own(alice, bob, clock):
    move_to(alice, clock, date(2026, 11, 20))
    seed(alice, months=4, seed=3)
    bob.relogin()
    assert insights(bob)["insights"] == []
