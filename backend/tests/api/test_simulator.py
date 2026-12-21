"""POST /simulate/purchase (Phase 4). Frozen at Wed 4 Nov 2026 12:00 IST; cycle 1–30 Nov,
27 days left including today."""

from datetime import date, timedelta

from tests.api.test_forecast import expense, seed
from tests.conftest import FOOD, TRANSPORT

TODAY = date(2026, 11, 4)


def simulate(api, price, **extra):
    return api.ok("POST", "/simulate/purchase", json={"price_paise": price} | extra)


def ten_days_of_food(api, budget=1_000_000, limits=()):
    """₹100 of food a day from 25 Oct to 3 Nov, ₹40 today: tier 0 (10 days of history)."""
    api.ok(
        "PUT",
        "/budget-plans",
        json={"budget_paise": budget, "category_limits": list(limits)},
    )
    for i in range(10):
        expense(api, 10_000, TODAY - timedelta(days=10 - i))
    expense(api, 4_000, TODAY)


def test_requires_login(client):
    assert client.post("/api/v1/simulate/purchase", json={"price_paise": 1}).status_code == 401


def test_validation(alice):
    assert alice.post("/simulate/purchase", json={"price_paise": 0}).status_code == 422
    for day in ("2026-11-03", "2026-12-01"):
        r = alice.post("/simulate/purchase", json={"price_paise": 100, "planned_date": day})
        assert r.status_code == 422
        assert r.json()["error"]["code"] == "planned_date_out_of_cycle"
    r = alice.post(
        "/simulate/purchase",
        json={"price_paise": 100, "category_id": "00000000-0000-0000-0000-000000000000"},
    )
    assert r.status_code == 422 and r.json()["error"]["code"] == "category_unknown"


def test_without_a_budget_or_income_it_says_what_is_missing(alice):
    r = simulate(alice, 100_000)
    assert r["verdict"] == "no_budget"
    assert r["headline"] == "Set a monthly budget to see how this fits."
    assert r["safe_to_spend"] is None and r["budget"] is None and r["savings"] is None
    assert r["probability"] is None and r["food_days"] is None
    assert r["earliest_fit"]["status"] == "no_plan"
    assert r["planned_date"] == TODAY.isoformat() and "not a guarantee" in r["disclaimer"]


def test_before_matches_home_and_forecast_and_after_adds_the_price(alice):
    ten_days_of_food(alice)
    count = len(alice.ok("GET", "/expenses")["items"])
    home = alice.ok("GET", "/dashboard")
    forecast = alice.ok("GET", "/forecast/current")

    r = simulate(alice, 200_000)
    assert r["meta"] == forecast["meta"] and r["meta"]["tier"] == 0
    b = r["budget"]
    assert b["projected_total"] == {
        "before": forecast["projected_total_paise"],
        "after": forecast["projected_total_paise"] + 200_000,
    }
    assert b["projected_total"]["before"] == 34_000 + 266_000  # spent + ₹100 × rest of cycle
    assert b["over_budget_by"] == {"before": 0, "after": 0} and b["overspend_caused_paise"] == 0

    sts = r["safe_to_spend"]
    assert sts["days_left"] == 27
    assert sts["daily_allowance"]["before"] == home["safe_to_spend"]["daily_allowance_paise"]
    assert sts["left_today"]["before"] == home["safe_to_spend"]["left_today_paise"]
    assert sts["left_today"]["after"] == sts["left_today"]["before"] - 200_000  # bought today
    # (₹10,000 budget − ₹300 spent before today − ₹2,000) ÷ 27 days
    assert sts["daily_allowance"]["after"] == (1_000_000 - 30_000 - 200_000) // 27

    assert r["probability"] is None  # tier 0: no probabilities, only the rough estimate
    assert r["verdict"] == "fits"
    assert r["headline"] == "Fits: you'd still finish about ₹5,000 under budget (estimate)."
    # ₹2,000 ÷ ₹100 of food a day over the 10 days of history
    assert r["food_days"] == {"days": 20.0, "average_daily_food_paise": 10_000, "based_on_days": 10}
    fit = r["earliest_fit"]
    assert (fit["status"], fit["date"], fit["basis"]) == ("fits_now", TODAY.isoformat(), "budget")
    assert fit["horizon_end"] == (TODAY + timedelta(days=90)).isoformat()

    # Nothing was saved.
    assert len(alice.ok("GET", "/expenses")["items"]) == count
    assert alice.ok("GET", "/dashboard")["spent_paise"] == home["spent_paise"]


def test_a_later_day_sets_the_money_aside_like_a_bill(alice):
    ten_days_of_food(alice)
    r = simulate(alice, 270_000, planned_date="2026-11-20")
    sts = r["safe_to_spend"]
    assert sts["daily_allowance"] == {"before": 970_000 // 27, "after": 700_000 // 27}
    # Today's safe amount shrinks by the smaller daily allowance, not by the whole price.
    assert sts["left_today"] == {"before": 970_000 // 27 - 4_000, "after": 700_000 // 27 - 4_000}
    assert r["planned_date"] == "2026-11-20"


def test_category_limit_impact(alice):
    ten_days_of_food(alice, limits=[{"category_id": FOOD, "limit_paise": 120_000}])
    r = simulate(alice, 100_000, category_id=FOOD)
    assert r["category_limit"] == {
        "category_id": FOOD,
        "name": "Food",
        "limit_paise": 120_000,
        "spent": {"before": 34_000, "after": 134_000},  # 1–4 Nov
        "over_limit_by_after_paise": 14_000,
    }
    assert simulate(alice, 100_000, category_id=TRANSPORT)["category_limit"] is None
    assert simulate(alice, 100_000)["category_limit"] is None


def test_over_budget(alice):
    ten_days_of_food(alice)
    r = simulate(alice, 800_000)
    assert r["verdict"] == "over_budget"
    assert r["budget"]["over_budget_by"] == {"before": 0, "after": 100_000}
    assert r["budget"]["overspend_caused_paise"] == 100_000
    assert r["headline"] == "This would take you about ₹1,000 over budget this cycle (estimate)."
    # December's ₹10,000 budget minus ₹3,100 of forecast food leaves less than ₹8,000 too.
    fit = r["earliest_fit"]
    assert (fit["status"], fit["date"]) == ("not_within_horizon", None)
    assert fit["message"] == "Not within the next 3 months within your monthly budget."


def test_savings_rule_with_income(alice):
    ten_days_of_food(alice, budget=4_500_000)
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
        json={"name": "Trip", "target_paise": 9_000_000, "monthly_contribution_paise": 500_000},
    )
    r = simulate(alice, 5_000_000)
    # Projected ₹3,000 + ₹50,000 against ₹55,000 income leaves ₹2,000 of the ₹5,000 savings.
    assert r["savings"] == {
        "income_paise": 5_500_000,
        "contributions_paise": 500_000,
        "taken_from_savings": {"before": 0, "after": 300_000},
    }
    fit = r["earliest_fit"]
    assert (fit["status"], fit["date"], fit["basis"]) == ("fits_later", "2026-12-01", "savings")
    assert "without cutting into your savings goals: 1 Dec" in fit["message"]

    huge = simulate(alice, 20_000_000)["earliest_fit"]
    assert (huge["status"], huge["date"]) == ("not_within_horizon", None)


def test_long_history_probabilities_are_reproducible(alice):
    seed(alice)
    forecast = alice.ok("GET", "/forecast/current")
    r = simulate(alice, 300_000)
    p = r["probability"]
    assert p["simulations"] == 1000 and p["same_seed"] is True
    assert p["overrun_probability_before"] == forecast["range"]["overrun_probability"]
    assert p["runway_early_before"] == forecast["range"]["runway"]["early"]
    assert p["overrun_probability_after"] >= p["overrun_probability_before"]
    if p["runway_early_before"] and p["runway_early_after"]:
        assert p["runway_early_after"] <= p["runway_early_before"]

    # Exit criterion: same request, same day → same answer, also after a new login.
    assert simulate(alice, 300_000) == r
    alice.relogin()
    assert simulate(alice, 300_000) == r

    big = simulate(alice, 100_000_000)
    assert big["verdict"] == "over_budget"
    assert big["probability"]["overrun_probability_after"] == 1.0
    assert big["probability"]["runway_early_after"] == TODAY.isoformat()


def test_users_only_simulate_on_their_own_data(alice, bob):
    seed(alice)
    assert simulate(bob, 100_000)["verdict"] == "no_budget"
