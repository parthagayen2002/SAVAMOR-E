"""Income sources, savings goals, budget plans and the cycle summary."""

import pytest

from tests.conftest import BILLS, FOOD, SHOPPING, TRANSPORT, error_code

# ---------- income ----------


@pytest.mark.parametrize(
    "body",
    [
        {"frequency": "monthly"},
        {"frequency": "weekly", "pay_day": 9},
        {"frequency": "biweekly"},
        {"frequency": "one_time", "anchor_date": "2026-11-10", "pay_day": 3},
        {"frequency": "yearly", "pay_day": 1},
    ],
)
def test_income_validation(alice, body):
    r = alice.post("/income-sources", json={"name": "Salary", "amount_paise": 100} | body)
    assert r.status_code == 422, r.text


def test_income_crud_and_merged_patch_validation(alice):
    inc = alice.ok(
        "POST",
        "/income-sources",
        201,
        json={"name": "Salary", "amount_paise": 5_500_000, "pay_day": 31},
    )
    assert inc["frequency"] == "monthly"
    r = alice.patch(f"/income-sources/{inc['id']}", json={"frequency": "biweekly"})
    assert r.status_code == 422  # biweekly needs anchor_date and must drop pay_day
    ok = alice.ok(
        "PATCH",
        f"/income-sources/{inc['id']}",
        json={"frequency": "biweekly", "anchor_date": "2026-11-06", "pay_day": None},
    )
    assert ok["frequency"] == "biweekly"
    assert alice.ok("GET", "/income-sources")[0]["id"] == inc["id"]
    assert alice.delete(f"/income-sources/{inc['id']}").status_code == 204
    assert alice.ok("GET", "/income-sources") == []


# ---------- savings goals ----------


def test_savings_goal_crud(alice):
    goal = alice.ok(
        "POST",
        "/savings-goals",
        201,
        json={
            "name": "Laptop",
            "target_paise": 8_000_000,
            "monthly_contribution_paise": 1_000_000,
            "target_date": "2027-06-30",
        },
    )
    assert goal["saved_paise"] == 0
    upd = alice.ok(
        "PATCH", f"/savings-goals/{goal['id']}", json={"saved_paise": 250_000, "target_date": None}
    )
    assert (upd["saved_paise"], upd["target_date"]) == (250_000, None)
    assert alice.patch(f"/savings-goals/{goal['id']}", json={"target_paise": 0}).status_code == 422
    assert (
        alice.patch(
            f"/savings-goals/{goal['id']}", json={"monthly_contribution_paise": -1}
        ).status_code
        == 422
    )
    assert alice.delete(f"/savings-goals/{goal['id']}").status_code == 204
    assert alice.ok("GET", "/savings-goals") == []


# ---------- budget plans ----------


def test_no_budget_returns_null(alice):
    assert alice.ok("GET", "/budget-plans/current") is None


def test_put_budget_and_replace_limits(alice):
    plan = alice.ok(
        "PUT",
        "/budget-plans",
        json={
            "budget_paise": 3_000_000,
            "category_limits": [
                {"category_id": FOOD, "limit_paise": 800_000},
                {"category_id": TRANSPORT, "limit_paise": 300_000},
            ],
        },
    )
    assert plan["effective_from"] == "2026-11-01"
    assert plan["warnings"] == []
    assert alice.ok("GET", "/budget-plans/current")["id"] == plan["id"]

    again = alice.ok(
        "PUT",
        "/budget-plans",
        json={
            "budget_paise": 1_000_000,
            "category_limits": [
                {"category_id": FOOD, "limit_paise": 900_000},
                {"category_id": SHOPPING, "limit_paise": 500_000},
            ],
        },
    )
    assert again["id"] == plan["id"]  # same cycle → updated in place
    assert {(c["category_id"], c["limit_paise"]) for c in again["category_limits"]} == {
        (FOOD, 900_000),
        (SHOPPING, 500_000),
    }
    assert [w["code"] for w in again["warnings"]] == ["category_limits_exceed_budget"]


def test_budget_validation(alice, bob):
    dup = alice.put(
        "/budget-plans",
        json={
            "budget_paise": 100,
            "category_limits": [
                {"category_id": FOOD, "limit_paise": 1},
                {"category_id": FOOD, "limit_paise": 2},
            ],
        },
    )
    assert error_code(dup) == "duplicate_category"
    bobs = bob.ok("POST", "/categories", 201, json={"name": "Bob only"})
    foreign = alice.put(
        "/budget-plans",
        json={
            "budget_paise": 100,
            "category_limits": [{"category_id": bobs["id"], "limit_paise": 1}],
        },
    )
    assert error_code(foreign) == "category_unknown"
    mid = alice.put("/budget-plans", json={"budget_paise": 100, "effective_from": "2026-11-15"})
    assert error_code(mid) == "not_cycle_start"
    past = alice.put("/budget-plans", json={"budget_paise": 100, "effective_from": "2026-10-01"})
    assert error_code(past) == "past_cycle"
    assert alice.put("/budget-plans", json={"budget_paise": 0}).status_code == 422


def test_future_plan_does_not_change_current_cycle(alice):
    alice.ok("PUT", "/budget-plans", json={"budget_paise": 3_000_000})
    future = alice.ok(
        "PUT", "/budget-plans", json={"budget_paise": 3_500_000, "effective_from": "2026-12-01"}
    )
    assert future["effective_from"] == "2026-12-01"
    assert alice.ok("GET", "/budget-plans/current")["budget_paise"] == 3_000_000


# ---------- cycle summary ----------


def test_empty_cycle_summary(alice):
    s = alice.ok("GET", "/cycles/current")
    assert (s["start"], s["end"], s["today"]) == ("2026-11-01", "2026-11-30", "2026-11-04")
    assert (s["days_total"], s["days_left"]) == (30, 27)
    assert s["budget_paise"] is None
    assert s["spent_paise"] == 0
    assert s["income_expected_paise"] is None
    assert s["warnings"] == []


def test_cycle_summary_totals(alice):
    alice.ok("PUT", "/budget-plans", json={"budget_paise": 4_500_000})
    post = lambda **b: alice.ok("POST", "/expenses", 201, json={"category_id": FOOD} | b)  # noqa: E731
    post(amount_paise=50_000)  # today, variable
    post(amount_paise=100_000, kind="one_off", spent_on="2026-11-03")
    post(amount_paise=7_000, spent_at="2026-10-31T23:30:00+05:30")  # previous cycle
    gone = post(amount_paise=99_999)
    alice.ok("DELETE", f"/expenses/{gone['id']}", 204)

    rent = alice.ok(
        "POST",
        "/recurring-expenses",
        201,
        json={
            "name": "Rent",
            "amount_paise": 1_800_000,
            "category_id": BILLS,
            "due_day": 1,
            "start_date": "2026-01-01",
        },
    )
    alice.ok(
        "POST",
        "/recurring-expenses",
        201,
        json={"name": "Phone", "amount_paise": 39_900, "category_id": BILLS, "due_day": 15},
    )
    alice.ok(
        "POST",
        f"/recurring-expenses/{rent['id']}/mark-paid",
        201,
        json={"occurrence_date": "2026-11-01", "spent_at": "2026-11-02T09:00:00+05:30"},
    )

    alice.ok(
        "POST",
        "/income-sources",
        201,
        json={"name": "Salary", "amount_paise": 5_500_000, "pay_day": 31},
    )
    alice.ok(
        "POST",
        "/savings-goals",
        201,
        json={
            "name": "Emergency",
            "target_paise": 10_000_000,
            "monthly_contribution_paise": 1_500_000,
        },
    )

    s = alice.ok("GET", "/cycles/current")
    assert s["budget_paise"] == 4_500_000
    assert s["spent_by_kind"] == {"variable": 50_000, "committed": 1_800_000, "one_off": 100_000}
    assert s["spent_paise"] == 1_950_000
    assert s["spent_today_paise"] == 50_000
    assert s["committed"]["paid_paise"] == 1_800_000
    assert s["committed"]["unpaid_paise"] == 39_900
    assert [(i["name"], i["status"]) for i in s["committed"]["items"]] == [
        ("Rent", "paid"),
        ("Phone", "unpaid"),
    ]
    assert s["income_expected_paise"] == 5_500_000  # pay_day 31 → 30 Nov
    assert s["savings_contributions_paise"] == 1_500_000
    # D1: 55,000 income − 45,000 budget = 10,000 < 15,000 savings → warn with the shortfall
    [warning] = s["warnings"]
    assert warning["code"] == "savings_shortfall"
    assert warning["data"]["shortfall_paise"] == 500_000


def test_no_savings_warning_when_income_covers_it(alice):
    alice.ok("PUT", "/budget-plans", json={"budget_paise": 3_000_000})
    alice.ok(
        "POST",
        "/income-sources",
        201,
        json={"name": "Salary", "amount_paise": 5_500_000, "pay_day": 1},
    )
    alice.ok(
        "POST",
        "/savings-goals",
        201,
        json={"name": "Trip", "target_paise": 100, "monthly_contribution_paise": 1_000_000},
    )
    assert alice.ok("GET", "/cycles/current")["warnings"] == []


def test_weekly_income_counts_each_payday(alice):
    alice.ok(
        "POST",
        "/income-sources",
        201,
        json={"name": "Tutoring", "amount_paise": 200_000, "frequency": "weekly", "pay_day": 6},
    )
    # Saturdays in Nov 2026: 7, 14, 21, 28
    assert alice.ok("GET", "/cycles/current")["income_expected_paise"] == 800_000


def test_custom_cycle_start_day(alice):
    alice.ok("PATCH", "/me", json={"cycle_start_day": 25})
    s = alice.ok("GET", "/cycles/current")
    assert (s["start"], s["end"], s["days_left"]) == ("2026-10-25", "2026-11-24", 21)
    plan = alice.ok("PUT", "/budget-plans", json={"budget_paise": 100})
    assert plan["effective_from"] == "2026-10-25"
