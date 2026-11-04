import pytest

from tests.conftest import BILLS, error_code

RENT = {"name": "Rent", "amount_paise": 1_800_000, "category_id": BILLS, "due_day": 5}


def create_rule(api, **overrides):
    return api.ok("POST", "/recurring-expenses", 201, json=RENT | overrides)


def test_create_defaults(alice):
    rule = create_rule(alice)
    assert rule["frequency"] == "monthly"
    assert rule["start_date"] == "2026-11-04"  # today in IST
    assert rule["is_active"] is True


@pytest.mark.parametrize(
    "overrides",
    [
        {"frequency": "weekly", "due_day": 9},
        {"frequency": "yearly"},
        {"due_month": 3},
        {"frequency": "biweekly"},
        {"start_date": "2026-11-10", "end_date": "2026-11-01"},
        {"due_day": 0},
        {"amount_paise": 0},
    ],
)
def test_create_validation(alice, overrides):
    assert alice.post("/recurring-expenses", json=RENT | overrides).status_code == 422


def test_upcoming_shows_overdue_unpaid_and_paid(alice):
    rent = create_rule(alice)  # due 5 Nov, starts today → unpaid
    wifi = create_rule(alice, name="WiFi", amount_paise=79900, due_day=2, start_date="2026-10-01")
    netflix = create_rule(
        alice, name="Netflix", amount_paise=19900, due_day=20, start_date="2026-01-01"
    )
    create_rule(alice, name="Old gym", due_day=10, is_active=False)

    alice.ok(
        "POST",
        f"/recurring-expenses/{netflix['id']}/mark-paid",
        201,
        json={"occurrence_date": "2026-11-20"},
    )  # paid in advance

    up = alice.ok("GET", "/recurring-expenses/upcoming")
    assert (up["window_start"], up["window_end"]) == ("2026-11-01", "2026-11-30")
    summary = [(i["name"], i["due_date"], i["status"]) for i in up["items"]]
    assert summary == [
        ("WiFi", "2026-11-02", "overdue"),
        ("Rent", "2026-11-05", "unpaid"),
        ("Netflix", "2026-11-20", "paid"),
    ]
    assert up["unpaid_total_paise"] == 1_800_000 + 79900
    assert up["items"][1]["recurring_expense_id"] == rent["id"]
    assert up["items"][0]["recurring_expense_id"] == wifi["id"]


def test_upcoming_through_extends_window(alice):
    create_rule(alice)
    up = alice.ok("GET", "/recurring-expenses/upcoming", params={"through": "2027-01-31"})
    assert [i["due_date"] for i in up["items"]] == ["2026-11-05", "2026-12-05", "2027-01-05"]
    assert (
        alice.get("/recurring-expenses/upcoming", params={"through": "2026-10-01"}).status_code
        == 422
    )
    assert (
        alice.get("/recurring-expenses/upcoming", params={"through": "2028-01-01"}).status_code
        == 422
    )


def test_mark_paid_creates_committed_expense_once(alice):
    rule = create_rule(alice)
    paid = alice.ok(
        "POST",
        f"/recurring-expenses/{rule['id']}/mark-paid",
        201,
        json={"occurrence_date": "2026-11-05"},
    )
    assert paid["kind"] == "committed"
    assert paid["source"] == "recurring"
    assert paid["amount_paise"] == 1_800_000
    assert paid["category_id"] == BILLS
    assert paid["merchant"] == "Rent"
    assert paid["occurrence_date"] == "2026-11-05"

    again = alice.post(
        f"/recurring-expenses/{rule['id']}/mark-paid", json={"occurrence_date": "2026-11-05"}
    )
    assert again.status_code == 409
    assert error_code(again) == "already_paid"


def test_mark_paid_custom_amount_and_validation(alice):
    rule = create_rule(alice)
    paid = alice.ok(
        "POST",
        f"/recurring-expenses/{rule['id']}/mark-paid",
        201,
        json={"occurrence_date": "2026-12-05", "amount_paise": 1_750_000},
    )
    assert paid["amount_paise"] == 1_750_000
    wrong_day = alice.post(
        f"/recurring-expenses/{rule['id']}/mark-paid", json={"occurrence_date": "2026-11-06"}
    )
    assert error_code(wrong_day) == "not_an_occurrence"
    before_start = alice.post(
        f"/recurring-expenses/{rule['id']}/mark-paid", json={"occurrence_date": "2026-10-05"}
    )
    assert error_code(before_start) == "not_an_occurrence"


def test_deleting_payment_frees_the_occurrence(alice):
    rule = create_rule(alice)
    paid = alice.ok(
        "POST",
        f"/recurring-expenses/{rule['id']}/mark-paid",
        201,
        json={"occurrence_date": "2026-11-05"},
    )
    alice.ok("DELETE", f"/expenses/{paid['id']}", 204)
    alice.ok(
        "POST",
        f"/recurring-expenses/{rule['id']}/mark-paid",
        201,
        json={"occurrence_date": "2026-11-05"},
    )


def test_paid_bill_kind_is_locked(alice):
    rule = create_rule(alice)
    paid = alice.ok(
        "POST",
        f"/recurring-expenses/{rule['id']}/mark-paid",
        201,
        json={"occurrence_date": "2026-11-05"},
    )
    r = alice.patch(f"/expenses/{paid['id']}", json={"kind": "variable"})
    assert error_code(r) == "kind_locked"
    assert (
        alice.ok("PATCH", f"/expenses/{paid['id']}", json={"amount_paise": 1_700_000})[
            "amount_paise"
        ]
        == 1_700_000
    )


def test_patch_revalidates_merged_rule(alice):
    rule = create_rule(alice)
    assert (
        alice.ok("PATCH", f"/recurring-expenses/{rule['id']}", json={"frequency": "weekly"})[
            "due_day"
        ]
        == 5
    )
    big_day = create_rule(alice, name="Fees", due_day=20)
    assert (
        alice.patch(
            f"/recurring-expenses/{big_day['id']}", json={"frequency": "weekly"}
        ).status_code
        == 422
    )
    yearly = create_rule(alice, name="Domain", frequency="yearly", due_month=3, due_day=15)
    assert (
        alice.patch(f"/recurring-expenses/{yearly['id']}", json={"due_month": None}).status_code
        == 422
    )
    assert alice.patch(f"/recurring-expenses/{rule['id']}", json={"name": None}).status_code == 422


def test_delete_rule_keeps_payment_history(alice):
    rule = create_rule(alice)
    paid = alice.ok(
        "POST",
        f"/recurring-expenses/{rule['id']}/mark-paid",
        201,
        json={"occurrence_date": "2026-11-05"},
    )
    assert alice.delete(f"/recurring-expenses/{rule['id']}").status_code == 204
    kept = alice.ok("GET", f"/expenses/{paid['id']}")
    assert kept["kind"] == "committed"
    assert kept["recurring_expense_id"] is None and kept["occurrence_date"] is None
    assert alice.ok("GET", "/recurring-expenses") == []
