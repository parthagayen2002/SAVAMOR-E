from datetime import date, timedelta

from sqlalchemy import func, select

from app.domain.forecast.models import MODELS
from app.models import BacktestRun
from tests.conftest import BILLS, FOOD

TODAY = date(2026, 11, 4)


def expense(api, amount, day: date, kind="variable", category=FOOD):
    return api.ok(
        "POST",
        "/expenses",
        201,
        json={
            "amount_paise": amount,
            "category_id": category,
            "spent_on": day.isoformat(),
            "kind": kind,
        },
    )


def seed(api, months=3, seed=7):
    return api.ok(
        "POST",
        "/demo/seed",
        201,
        json={"profile": "young_professional", "months": months, "seed": seed},
    )


def runs(app) -> int:
    with app.state.session_factory() as db:
        return db.scalar(select(func.count()).select_from(BacktestRun))


def test_empty_user_is_locked_with_no_history(alice):
    board = alice.ok("GET", "/forecast/leaderboard")
    assert board["status"] == "locked" and board["models"] == [] and board["backtest"] is None
    assert board["meta"]["tier"] == 0
    assert board["meta"]["label"] == "No spending history yet"
    assert board["meta"]["allowed_badges"] == ["rough_estimate"]
    assert board["meta"]["unlock_in_days"] == 14 and board["meta"]["as_of"] is None

    f = alice.ok("GET", "/forecast/current")
    assert f["days_left"] == 27 and len(f["daily"]) == 27
    assert f["variable_forecast_paise"] == 0 and f["projected_total_paise"] == 0
    assert f["budget_paise"] is None and f["projected_vs_budget_paise"] is None
    assert "not a guarantee" in f["disclaimer"]


def test_tier_0_is_a_labelled_run_rate(alice):
    alice.ok("PUT", "/budget-plans", json={"budget_paise": 1_000_000, "category_limits": []})
    for i in range(10):  # 25 Oct → 3 Nov, ₹100 a day
        expense(alice, 10_000, TODAY - timedelta(days=10 - i))
    expense(alice, 4_000, TODAY)  # today: counts as spent, not as history

    f = alice.ok("GET", "/forecast/current")
    meta = f["meta"]
    assert meta["tier"] == 0 and meta["history_days"] == 10
    assert meta["label"] == "Rough estimate · based on 10 days"
    assert meta["note"] == "Based on your average so far. Forecast unlocks in 4 days."
    assert meta["model"] == "naive_mean_28" and meta["allowed_badges"] == ["rough_estimate"]
    assert meta["as_of"] == "2026-11-03"

    assert f["daily"][0] == {"date": "2026-11-04", "variable_paise": 6_000}  # ₹100 − ₹40 spent
    assert f["daily"][-1] == {"date": "2026-11-30", "variable_paise": 10_000}
    assert f["variable_forecast_paise"] == 6_000 + 26 * 10_000
    assert f["spent_paise"] == 3 * 10_000 + 4_000  # 1–3 Nov + today
    assert f["projected_total_paise"] == f["spent_paise"] + 266_000
    assert f["projected_vs_budget_paise"] == f["projected_total_paise"] - 1_000_000
    assert alice.ok("GET", "/forecast/leaderboard")["status"] == "locked"


def test_committed_and_one_off_spending_never_trains_the_model(alice):
    for i in range(10):
        expense(alice, 10_000, TODAY - timedelta(days=10 - i))
    expense(alice, 900_000, TODAY - timedelta(days=3), kind="one_off")
    expense(alice, 1_500_000, TODAY - timedelta(days=2), kind="committed", category=BILLS)
    f = alice.ok("GET", "/forecast/current")
    assert f["meta"]["history_days"] == 10
    assert f["daily"][1]["variable_paise"] == 10_000  # still ₹100/day
    assert f["spent_paise"] == 3 * 10_000 + 2_400_000  # but they do count as spent


def test_unpaid_bills_are_part_of_the_projection(alice):
    expense(alice, 10_000, TODAY - timedelta(days=1))
    alice.ok(
        "POST",
        "/recurring-expenses",
        201,
        json={
            "name": "Rent",
            "amount_paise": 1_800_000,
            "category_id": BILLS,
            "due_day": 20,
            "start_date": "2026-10-01",
        },
    )
    f = alice.ok("GET", "/forecast/current")
    assert f["bills_remaining_paise"] == 1_800_000
    assert f["projected_total_paise"] == f["spent_paise"] + 1_800_000 + f["variable_forecast_paise"]


def test_tier_2_leaderboard_on_demo_data(alice):
    seed(alice)
    board = alice.ok("GET", "/forecast/leaderboard")
    meta = board["meta"]
    assert meta["tier"] == 2 and meta["history_days"] >= 60 and meta["unlock_in_days"] is None
    assert board["status"] == "ok" and meta["allowed_badges"] == [
        "forecast",
        "backtested",
        "range",
        "overrun_probability",  # the demo data includes a budget
        "leaderboard",
    ]
    assert meta["label"] == "Forecast · best of 9 models"
    bt = board["backtest"]
    assert bt["horizon_days"] == 14 and bt["min_train_days"] == 28 and bt["step_days"] == 2
    # Every origin that leaves a full 14-day horizon, every 2nd day, capped at 30.
    assert bt["n_origins"] == min(30, (meta["history_days"] - 14 - 28) // 2 + 1)

    rows = board["models"]
    assert {r["name"] for r in rows} == set(MODELS)
    assert [r["rank"] for r in rows] == list(range(1, 10))
    maes = [r["cum_mae_paise"] for r in rows]
    assert maes == sorted(maes) and all(m > 0 for m in maes)
    assert sum(r["selected"] for r in rows) == 1
    selected = next(r for r in rows if r["selected"])
    assert selected["name"] == meta["model"]
    baseline = next(r for r in rows if r["is_baseline"])
    assert baseline["skill_vs_baseline"] == 0
    assert all(
        (r["skill_vs_baseline"] > 0) == (r["cum_mae_paise"] < baseline["cum_mae_paise"])
        for r in rows
        if not r["is_baseline"]
    )

    f = alice.ok("GET", "/forecast/current")
    assert f["meta"]["model"] == selected["name"]
    assert (
        f["projected_total_paise"]
        == f["spent_paise"] + f["bills_remaining_paise"] + f["variable_forecast_paise"]
    )
    assert [d["date"] for d in f["daily"]] == [
        (TODAY + timedelta(days=i)).isoformat() for i in range(27)
    ]


def test_selection_follows_the_rules(alice):
    seed(alice, seed=11)
    board = alice.ok("GET", "/forecast/leaderboard")
    rows = {r["name"]: r for r in board["models"]}
    best = board["models"][0]
    reason = board["selection_reason"]
    if reason == "lowest_error":
        assert rows[board["meta"]["model"]] == best
    else:
        assert reason == "baseline_within_margin"
        assert board["meta"]["model"] == "naive_mean_28"
        assert rows["naive_mean_28"]["cum_mae_paise"] <= best["cum_mae_paise"] * 1.05 + 1
        assert "as accurate" in board["meta"]["note"]


def test_backtest_is_cached_until_the_history_changes(app, alice, clock):
    seed(alice)
    first = alice.ok("GET", "/forecast/leaderboard")["backtest"]["computed_at"]
    clock.advance(hours=2)
    alice.relogin()
    assert alice.ok("GET", "/forecast/leaderboard")["backtest"]["computed_at"] == first
    alice.ok("GET", "/forecast/current")  # shares the same cached run
    assert runs(app) == 1

    # A backdated expense changes the history → recomputed.
    expense(alice, 50_000, TODAY - timedelta(days=5))
    second = alice.ok("GET", "/forecast/leaderboard")["backtest"]["computed_at"]
    assert second != first and runs(app) == 1  # older run replaced, not kept

    # Spending today does not touch the history (today is excluded) → still cached.
    expense(alice, 50_000, TODAY)
    assert alice.ok("GET", "/forecast/leaderboard")["backtest"]["computed_at"] == second

    # The next day yesterday joins the history → recomputed.
    clock.advance(days=1)
    alice.relogin()
    board = alice.ok("GET", "/forecast/leaderboard")
    assert board["backtest"]["computed_at"] != second
    assert board["meta"]["as_of"] == TODAY.isoformat()


def test_wiping_demo_data_drops_cached_backtests(app, alice):
    seed(alice)
    alice.ok("GET", "/forecast/leaderboard")
    assert runs(app) == 1
    alice.ok("DELETE", "/demo/data")
    assert runs(app) == 0
    assert alice.ok("GET", "/forecast/leaderboard")["status"] == "locked"


def test_users_only_see_their_own_forecast(alice, bob):
    seed(alice)
    assert alice.ok("GET", "/forecast/leaderboard")["status"] == "ok"
    assert bob.ok("GET", "/forecast/leaderboard")["status"] == "locked"
    assert bob.ok("GET", "/forecast/current")["spent_paise"] == 0


def test_forecast_requires_login(client):
    assert client.get("/api/v1/forecast/current").status_code == 401
    assert client.get("/api/v1/forecast/leaderboard").status_code == 401


# ---------- Phase 3B: range, overrun probability, runway ----------


def test_tier_0_has_no_range(alice):
    alice.ok("PUT", "/budget-plans", json={"budget_paise": 1_000_000, "category_limits": []})
    for i in range(10):
        expense(alice, 10_000, TODAY - timedelta(days=10 - i))
    f = alice.ok("GET", "/forecast/current")
    assert f["range"] is None
    assert "range" not in f["meta"]["allowed_badges"]


def test_range_overrun_probability_and_runway_on_demo_data(alice, clock):
    seed(alice)
    board = alice.ok("GET", "/forecast/leaderboard")
    assert all(0 <= r["coverage"] <= 1 for r in board["models"] if not r["failed"])
    assert board["backtest"]["coverage_target"] == 0.8

    f = alice.ok("GET", "/forecast/current")
    r = f["range"]
    assert r["simulations"] == 1000
    assert r["p10_total_paise"] <= r["p50_total_paise"] <= r["p90_total_paise"]
    assert len(r["fan"]) == f["days_left"] == 27
    assert r["fan"][0]["date"] == TODAY.isoformat()
    assert r["fan"][-1]["p50_paise"] == r["p50_total_paise"]
    floor = f["spent_paise"]
    for prev, cur in zip(r["fan"], r["fan"][1:], strict=False):
        assert floor <= cur["p10_paise"] <= cur["p50_paise"] <= cur["p90_paise"]
        assert cur["p50_paise"] >= prev["p50_paise"]  # cumulative
    # The model sets the centre: the range brackets the point forecast.
    assert r["p10_total_paise"] <= f["projected_total_paise"] <= r["p90_total_paise"]
    selected = next(m for m in board["models"] if m["selected"])
    assert r["coverage"] == selected["coverage"]
    assert f"{round(r['coverage'] * 100)}% of the time" in r["note"]

    assert 0 <= r["overrun_probability"] <= 1
    runway = r["runway"]
    dates = [d for d in (runway["early"], runway["median"], runway["late"]) if d]
    assert dates == sorted(dates)
    if r["overrun_probability"] < 0.5:
        assert runway["median"] is None

    # Same day, same numbers (seeded by user and date) — even after a new login.
    alice.relogin()
    assert alice.ok("GET", "/forecast/current")["range"] == r


def test_a_tiny_budget_makes_overrun_certain(alice):
    seed(alice)
    alice.ok("PUT", "/budget-plans", json={"budget_paise": 100, "category_limits": []})
    r = alice.ok("GET", "/forecast/current")["range"]
    assert r["overrun_probability"] == 1.0
    assert r["runway"] == {"early": TODAY.isoformat()} | {
        "median": TODAY.isoformat(),
        "late": TODAY.isoformat(),
    }
