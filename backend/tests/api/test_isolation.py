"""Every user-owned resource must be invisible and immutable to other users (404, not 403,
so ids can't be probed)."""

from tests.conftest import BILLS, FOOD, error_code


def test_users_cannot_see_or_touch_each_others_data(alice, bob):
    expense = alice.ok(
        "POST",
        "/expenses",
        201,
        json={"amount_paise": 100, "category_id": FOOD, "tags": ["secret"], "merchant": "Hidden"},
    )
    category = alice.ok("POST", "/categories", 201, json={"name": "Alice only"})
    rule = alice.ok(
        "POST",
        "/recurring-expenses",
        201,
        json={"name": "Rent", "amount_paise": 100, "category_id": BILLS, "due_day": 5},
    )
    income = alice.ok(
        "POST", "/income-sources", 201, json={"name": "Pay", "amount_paise": 100, "pay_day": 1}
    )
    goal = alice.ok("POST", "/savings-goals", 201, json={"name": "Goal", "target_paise": 100})
    alice.ok("PUT", "/budget-plans", json={"budget_paise": 100})

    # reads
    assert bob.get(f"/expenses/{expense['id']}").status_code == 404
    assert bob.ok("GET", "/expenses")["items"] == []
    assert bob.ok("GET", "/merchants") == []
    assert bob.ok("GET", "/tags") == []
    assert category["id"] not in [
        c["id"] for c in bob.ok("GET", "/categories", params={"include_archived": True})
    ]
    assert bob.ok("GET", "/recurring-expenses") == []
    assert bob.ok("GET", "/recurring-expenses/upcoming")["items"] == []
    assert bob.ok("GET", "/income-sources") == []
    assert bob.ok("GET", "/savings-goals") == []
    assert bob.ok("GET", "/budget-plans/current") is None
    assert bob.ok("GET", "/cycles/current")["spent_paise"] == 0
    export = bob.get("/expenses/export.csv").content.decode()
    assert "Hidden" not in export

    # writes
    assert bob.patch(f"/expenses/{expense['id']}", json={"amount_paise": 1}).status_code == 404
    assert bob.delete(f"/expenses/{expense['id']}").status_code == 404
    assert bob.patch(f"/categories/{category['id']}", json={"name": "x"}).status_code == 404
    assert bob.delete(f"/categories/{category['id']}").status_code == 404
    assert bob.patch(f"/recurring-expenses/{rule['id']}", json={"name": "x"}).status_code == 404
    assert bob.delete(f"/recurring-expenses/{rule['id']}").status_code == 404
    assert (
        bob.post(
            f"/recurring-expenses/{rule['id']}/mark-paid", json={"occurrence_date": "2026-11-05"}
        ).status_code
        == 404
    )
    assert bob.patch(f"/income-sources/{income['id']}", json={"name": "x"}).status_code == 404
    assert bob.delete(f"/income-sources/{income['id']}").status_code == 404
    assert bob.patch(f"/savings-goals/{goal['id']}", json={"name": "x"}).status_code == 404
    assert bob.delete(f"/savings-goals/{goal['id']}").status_code == 404

    # bob can't attach alice's category to his own data
    r = bob.post("/expenses", json={"amount_paise": 1, "category_id": category["id"]})
    assert error_code(r) == "category_unknown"
    r = bob.post(
        "/recurring-expenses",
        json={"name": "x", "amount_paise": 1, "category_id": category["id"], "due_day": 1},
    )
    assert error_code(r) == "category_unknown"

    # bob's tag with the same name is his own
    bob.ok(
        "POST", "/expenses", 201, json={"amount_paise": 1, "category_id": FOOD, "tags": ["secret"]}
    )
    assert alice.ok("GET", "/tags") == [{"name": "secret", "count": 1}]
    assert bob.ok("GET", "/tags") == [{"name": "secret", "count": 1}]

    # alice's data is untouched
    assert alice.ok("GET", f"/expenses/{expense['id']}")["amount_paise"] == 100
