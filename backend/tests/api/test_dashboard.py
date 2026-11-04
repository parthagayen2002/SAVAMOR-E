from datetime import UTC, datetime

from tests.conftest import BILLS, FOOD, SHOPPING, TRANSPORT


def expense(api, amount, category=FOOD, **extra):
    return api.ok(
        "POST", "/expenses", 201, json={"amount_paise": amount, "category_id": category, **extra}
    )


def bill(api, name, amount, due_day, start="2026-10-01"):
    return api.ok(
        "POST",
        "/recurring-expenses",
        201,
        json={
            "name": name,
            "amount_paise": amount,
            "category_id": BILLS,
            "due_day": due_day,
            "start_date": start,
        },
    )


def test_empty_user(alice):
    d = alice.ok("GET", "/dashboard")
    assert d["cycle"] == {
        "start": "2026-11-01",
        "end": "2026-11-30",
        "today": "2026-11-04",
        "days_total": 30,
        "days_left": 27,
        "days_elapsed": 3,
    }
    assert d["budget_paise"] is None and d["remaining_paise"] is None
    assert d["safe_to_spend"] is None and d["runway"] is None
    assert d["spent_paise"] == d["spent_today_paise"] == 0
    assert d["average_daily_spend_paise"] == 0
    assert d["bills"] == {"overdue": [], "upcoming": [], "unpaid_total_paise": 0}
    assert d["recent_transactions"] == [] and d["category_breakdown"] == []
    assert d["savings"] == {"goals": [], "monthly_contributions_paise": 0}
    assert d["has_synthetic_data"] is False and d["warnings"] == []


def test_full_home_summary(alice):
    alice.ok(
        "PUT",
        "/budget-plans",
        json={
            "budget_paise": 3_000_000,
            "category_limits": [
                {"category_id": FOOD, "limit_paise": 300_000},
                {"category_id": TRANSPORT, "limit_paise": 200_000},
            ],
        },
    )
    expense(alice, 120_000, spent_on="2026-11-01")
    expense(alice, 30_000, TRANSPORT, spent_on="2026-11-02")
    expense(alice, 500_000, SHOPPING, kind="one_off", spent_on="2026-11-03")
    expense(alice, 25_000)  # today
    wifi = bill(alice, "WiFi", 80_000, 2)  # overdue
    bill(alice, "Rent", 1_200_000, 5)  # upcoming
    alice.ok(
        "POST",
        "/savings-goals",
        201,
        json={
            "name": "Laptop",
            "target_paise": 6_000_000,
            "saved_paise": 1_500_000,
            "monthly_contribution_paise": 500_000,
        },
    )

    d = alice.ok("GET", "/dashboard")
    assert d["spent_paise"] == 675_000
    assert d["remaining_paise"] == 3_000_000 - 675_000
    assert d["spent_today_paise"] == 25_000
    # (budget 30,000 − spent before today 6,500 − unpaid bills 12,800) / 27 days
    s = d["safe_to_spend"]
    assert s["daily_allowance_paise"] == (3_000_000 - 650_000 - 1_280_000) // 27
    assert s["left_today_paise"] == s["daily_allowance_paise"] - 25_000
    assert s["bills_reserved_paise"] == 1_280_000 and s["days_left"] == 27
    # variable spending only, over the 3 complete days (the one-off is excluded)
    assert d["average_daily_spend_paise"] == 150_000 // 3
    assert d["runway"]["label"].startswith("Rough estimate")
    assert d["runway"]["projected_total_paise"] == 675_000 + 1_280_000 + 26 * 50_000
    assert [b["name"] for b in d["bills"]["overdue"]] == ["WiFi"]
    assert d["bills"]["overdue"][0]["recurring_expense_id"] == wifi["id"]
    assert [b["name"] for b in d["bills"]["upcoming"]] == ["Rent"]
    assert len(d["recent_transactions"]) == 4
    cats = {c["name"]: c for c in d["category_breakdown"]}
    assert cats["Shopping"]["spent_paise"] == 500_000 and cats["Shopping"]["limit_paise"] is None
    assert cats["Food"]["percent_of_limit"] == round(145_000 / 300_000 * 100, 1)
    assert cats["Transport"]["over_limit"] is False
    assert d["category_breakdown"][0]["name"] == "Shopping"  # biggest first
    assert d["savings"]["goals"][0]["progress"] == 0.25
    assert d["warnings"] == []


def test_paying_todays_bill_keeps_allowance_and_left_today(alice, clock):
    clock.set(datetime(2026, 11, 5, 6, 30, tzinfo=UTC))  # rent due today
    alice.relogin()
    alice.ok("PUT", "/budget-plans", json={"budget_paise": 3_000_000})
    rent = bill(alice, "Rent", 1_200_000, 5)
    expense(alice, 40_000)
    before = alice.ok("GET", "/dashboard")["safe_to_spend"]
    alice.ok(
        "POST",
        f"/recurring-expenses/{rent['id']}/mark-paid",
        201,
        json={"occurrence_date": "2026-11-05"},
    )
    after = alice.ok("GET", "/dashboard")
    assert after["safe_to_spend"]["daily_allowance_paise"] == before["daily_allowance_paise"]
    assert after["safe_to_spend"]["left_today_paise"] == before["left_today_paise"]
    assert after["spent_today_paise"] == 1_240_000
    # Next day the payment is ordinary "spent before today"; nothing is reserved any more.
    clock.advance(days=1)
    alice.relogin()
    nxt = alice.ok("GET", "/dashboard")["safe_to_spend"]
    assert nxt["spent_before_today_paise"] == 1_240_000 and nxt["bills_reserved_paise"] == 0


def test_single_day_first_day_of_cycle(alice, clock):
    clock.set(datetime(2026, 11, 1, 2, 30, tzinfo=UTC))  # 08:00 IST on day 1
    alice.ok("PUT", "/budget-plans", json={"budget_paise": 3_000_000})
    bill(alice, "Rent", 1_200_000, 5)
    expense(alice, 15_000)
    d = alice.ok("GET", "/dashboard")
    assert d["cycle"]["days_elapsed"] == 0 and d["cycle"]["days_left"] == 30
    assert d["average_daily_spend_paise"] is None
    assert d["runway"] is None  # no complete day yet → no pace to project
    assert d["safe_to_spend"]["daily_allowance_paise"] == (3_000_000 - 1_200_000) // 30
    assert d["safe_to_spend"]["left_today_paise"] == 60_000 - 15_000


def test_warnings_deficit_and_category_over_limit(alice):
    alice.ok(
        "PUT",
        "/budget-plans",
        json={
            "budget_paise": 100_000,
            "category_limits": [{"category_id": FOOD, "limit_paise": 50_000}],
        },
    )
    expense(alice, 90_000, spent_on="2026-11-02")
    bill(alice, "Phone", 30_000, 20)
    d = alice.ok("GET", "/dashboard")
    assert {w["code"] for w in d["warnings"]} == {"budget_deficit", "category_over_limit"}
    assert d["safe_to_spend"]["is_deficit"] and d["safe_to_spend"]["deficit_paise"] == 20_000
    assert d["safe_to_spend"]["daily_allowance_paise"] == 0
    # ₹900 spent so far + ₹300/day average → passes the ₹1,000 budget tomorrow
    assert d["runway"]["runs_out_on"] == "2026-11-05"


def test_recent_transactions_are_newest_five(alice):
    for day in range(1, 5):
        expense(alice, 1000 * day, spent_at=f"2026-11-0{day}T09:00:00+05:30")
        expense(alice, 100 * day, spent_at=f"2026-11-0{day}T08:00:00+05:30")
    recent = alice.ok("GET", "/dashboard")["recent_transactions"]
    assert [e["amount_paise"] for e in recent] == [4000, 400, 3000, 300, 2000]


def test_demo_data_flag(alice):
    alice.ok("POST", "/demo/seed", 201, json={"profile": "student", "months": 3})
    d = alice.ok("GET", "/dashboard")
    assert d["has_synthetic_data"] is True
    assert d["safe_to_spend"] is not None and d["runway"] is not None
    assert d["savings"]["goals"][0]["is_synthetic"] is True
