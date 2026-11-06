"""Wishlist with a 48-hour cooling-off (Phase 5B). Frozen at Wed 4 Nov 2026 12:00 IST."""

from tests.api.test_simulator import simulate, ten_days_of_food
from tests.conftest import FOOD, OTHER, SHOPPING, error_code


def add(api, name="Headphones", price=249_900, **extra):
    return api.ok("POST", "/wishlist", 201, json={"name": name, "price_paise": price} | extra)


def later(api, clock, **delta):
    clock.advance(**delta)
    api.relogin()  # access tokens last 15 minutes


def test_requires_login(client):
    assert client.get("/api/v1/wishlist").status_code == 401


def test_validation(alice):
    assert alice.post("/wishlist", json={"name": "", "price_paise": 100}).status_code == 422
    assert alice.post("/wishlist", json={"name": "X", "price_paise": 0}).status_code == 422
    r = alice.post(
        "/wishlist",
        json={
            "name": "X",
            "price_paise": 100,
            "category_id": "00000000-0000-0000-0000-000000000000",
        },
    )
    assert r.status_code == 422 and error_code(r) == "category_unknown"


def test_new_item_cools_off_for_48_hours(alice, clock):
    item = add(alice, category_id=SHOPPING, note="Sony, on sale")
    assert item["state"] == "cooling" and item["hours_left"] == 48
    assert item["category_name"] == "Shopping" and item["origin"] == "manual"
    assert item["cooling_until"].startswith("2026-11-06T06:30:00")

    r = alice.post(f"/wishlist/{item['id']}/buy", json={})
    assert r.status_code == 409 and error_code(r) == "still_cooling"
    assert r.json()["error"]["data"]["hours_left"] == 48
    assert "48 h left" in r.json()["error"]["message"]

    later(alice, clock, hours=47, minutes=1)
    assert alice.ok("GET", "/wishlist")["items"][0]["hours_left"] == 1
    assert alice.post(f"/wishlist/{item['id']}/buy", json={}).status_code == 409

    later(alice, clock, minutes=59)  # exactly 48 h
    listed = alice.ok("GET", "/wishlist")
    assert listed["items"][0]["state"] == "ready" and listed["items"][0]["hours_left"] is None
    assert listed["summary"]["ready"] == 1 and listed["cooling_hours"] == 48


def test_buying_after_the_wait_records_a_one_off_expense(alice, clock):
    item = add(alice, price=120_000, category_id=SHOPPING)
    later(alice, clock, hours=48)
    bought = alice.ok("POST", f"/wishlist/{item['id']}/buy", json={})
    assert bought["state"] == "bought" and bought["expense_id"]
    assert bought["fit"] is None and bought["decided_at"]

    expense = alice.ok("GET", f"/expenses/{bought['expense_id']}")
    assert expense["amount_paise"] == 120_000 and expense["note"] == "Headphones"
    assert expense["kind"] == "one_off" and expense["category_id"] == SHOPPING
    assert expense["spent_at"].startswith("2026-11-06")

    r = alice.post(f"/wishlist/{item['id']}/buy", json={})  # only once
    assert r.status_code == 409 and error_code(r) == "already_bought"
    summary = alice.ok("GET", "/wishlist")["summary"]
    assert (summary["bought"], summary["bought_paise"]) == (1, 120_000)


def test_buy_defaults_to_other_and_can_override_category_and_day(alice, clock):
    a, b = add(alice, "Gift"), add(alice, "Shoes")
    later(alice, clock, hours=49)
    one = alice.ok("POST", f"/wishlist/{a['id']}/buy", json={})
    assert alice.ok("GET", f"/expenses/{one['expense_id']}")["category_id"] == OTHER
    two = alice.ok(
        "POST", f"/wishlist/{b['id']}/buy", json={"category_id": FOOD, "spent_on": "2026-11-05"}
    )
    expense = alice.ok("GET", f"/expenses/{two['expense_id']}")
    assert expense["category_id"] == FOOD and expense["spent_at"].startswith("2026-11-05")
    assert two["category_name"] == "Food"


def test_dropping_counts_as_saved_by_waiting(alice):
    a, b = add(alice, "Jacket", 300_000), add(alice, "Game", 150_000)
    add(alice, "Book", 50_000)
    dropped = alice.ok("POST", f"/wishlist/{a['id']}/drop")  # allowed while cooling
    assert dropped["state"] == "dropped"
    alice.ok("POST", f"/wishlist/{b['id']}/drop")
    r = alice.post(f"/wishlist/{b['id']}/drop")
    assert r.status_code == 409 and error_code(r) == "already_dropped"
    s = alice.ok("GET", "/wishlist")["summary"]
    assert (s["dropped"], s["dropped_paise"], s["cooling"]) == (2, 450_000, 1)
    assert alice.post(f"/wishlist/{a['id']}/wait").status_code == 409
    assert alice.patch(f"/wishlist/{a['id']}", json={"name": "Coat"}).status_code == 409


def test_still_thinking_adds_a_day(alice, clock):
    item = add(alice)
    later(alice, clock, hours=50)
    again = alice.ok("POST", f"/wishlist/{item['id']}/wait")
    assert again["state"] == "cooling" and again["hours_left"] == 24
    assert again["cooling_until"].startswith("2026-11-07T08:30:00")


def test_edit_and_delete(alice, clock):
    item = add(alice)
    edited = alice.ok(
        "PATCH",
        f"/wishlist/{item['id']}",
        json={"name": "Earbuds", "price_paise": 99_900, "category_id": SHOPPING, "note": " "},
    )
    assert (edited["name"], edited["price_paise"], edited["category_name"]) == (
        "Earbuds",
        99_900,
        "Shopping",
    )
    assert edited["note"] is None and edited["cooling_until"] == item["cooling_until"]
    later(alice, clock, hours=48)
    bought = alice.ok("POST", f"/wishlist/{item['id']}/buy", json={})
    alice.ok("DELETE", f"/wishlist/{item['id']}", 204)
    assert alice.ok("GET", "/wishlist")["items"] == []
    assert alice.ok("GET", f"/expenses/{bought['expense_id']}")  # the purchase stays
    assert alice.delete(f"/wishlist/{item['id']}").status_code == 404


def test_order_ready_first_then_soonest_cooling_then_decided(alice, clock):
    add(alice, "Old")
    later(alice, clock, hours=10)
    add(alice, "Newer")
    gone = add(alice, "Gone")
    alice.ok("POST", f"/wishlist/{gone['id']}/drop")
    later(alice, clock, hours=40)  # Old is ready (50 h), Newer has 8 h left
    names = [i["name"] for i in alice.ok("GET", "/wishlist")["items"]]
    assert names == ["Old", "Newer", "Gone"]
    states = [i["state"] for i in alice.ok("GET", "/wishlist")["items"]]
    assert states == ["ready", "cooling", "dropped"]


def test_fit_matches_the_simulator(alice):
    ten_days_of_food(alice)  # ₹10,000 budget, about ₹100 a day of food
    small, huge = add(alice, "Book", 50_000), add(alice, "Laptop", 9_000_000)
    items = {i["name"]: i for i in alice.ok("GET", "/wishlist")["items"]}
    for item, price in ((small, 50_000), (huge, 9_000_000)):
        sim = simulate(alice, price)["earliest_fit"]
        fit = items[item["name"]]["fit"]
        assert (fit["status"], fit["date"], fit["message"]) == (
            sim["status"],
            sim["date"],
            sim["message"],
        )
    assert items["Book"]["fit"]["status"] == "fits_now"
    assert items["Laptop"]["fit"]["status"] == "not_within_horizon"


def test_without_a_budget_fit_says_what_is_missing(alice):
    add(alice)
    fit = alice.ok("GET", "/wishlist")["items"][0]["fit"]
    assert fit["status"] == "no_plan" and "budget" in fit["message"]


def test_from_the_simulator(alice):
    item = add(alice, "Concert ticket", 250_000, origin="simulator")
    assert item["origin"] == "simulator"
    assert (
        alice.post("/wishlist", json={"name": "X", "price_paise": 1, "origin": "sms"}).status_code
        == 422
    )


def test_items_are_private(alice, bob):
    item = add(alice)
    for method, path in (
        ("GET", None),
        ("PATCH", f"/wishlist/{item['id']}"),
        ("POST", f"/wishlist/{item['id']}/drop"),
        ("DELETE", f"/wishlist/{item['id']}"),
    ):
        if path is None:
            assert bob.ok("GET", "/wishlist")["items"] == []
            continue
        kw = {"json": {"name": "Mine"}} if method == "PATCH" else {}
        assert bob.request(method, path, **kw).status_code == 404


def test_the_list_has_a_limit(alice, monkeypatch):
    from app.services import wishlist

    monkeypatch.setattr(wishlist, "MAX_WAITING", 2)
    add(alice), add(alice)
    r = alice.post("/wishlist", json={"name": "Third", "price_paise": 100})
    assert r.status_code == 409 and error_code(r) == "wishlist_full"


def test_adding_an_item_does_not_change_home(alice):
    """A wish is not spending: Home only changes when it is bought."""
    ten_days_of_food(alice)
    before = alice.ok("GET", "/dashboard")
    add(alice, "Phone", 1_500_000)
    after = alice.ok("GET", "/dashboard")
    assert before == after
