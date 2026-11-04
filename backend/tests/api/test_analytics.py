from datetime import UTC, datetime

from sqlalchemy import select

from app.models import Expense
from tests.conftest import FOOD, SHOPPING, TRANSPORT, error_code


def expense(api, amount, when, category=FOOD, **extra):
    key = "spent_on" if len(when) == 10 else "spent_at"
    body = {"amount_paise": amount, "category_id": category, key: when, **extra}
    return api.ok("POST", "/expenses", 201, json=body)


# ---------- totals ----------


def test_empty_user_daily_defaults(alice):
    t = alice.ok("GET", "/analytics/totals")
    assert t["granularity"] == "day"
    assert (t["date_from"], t["date_to"]) == ("2026-10-06", "2026-11-04")
    assert len(t["buckets"]) == 30
    assert all(b["total_paise"] == 0 for b in t["buckets"])
    assert t["total_paise"] == 0 and t["average_per_bucket_paise"] == 0


def test_daily_totals_use_local_days(alice):
    expense(alice, 1000, "2026-10-31T23:30:00+05:30")
    expense(alice, 2000, "2026-11-01T00:15:00+05:30")
    expense(alice, 500, "2026-11-01")
    t = alice.ok("GET", "/analytics/totals", params={"from": "2026-10-31", "to": "2026-11-02"})
    assert [(b["start"], b["total_paise"], b["count"]) for b in t["buckets"]] == [
        ("2026-10-31", 1000, 1),
        ("2026-11-01", 2500, 2),
        ("2026-11-02", 0, 0),
    ]
    assert t["average_per_bucket_paise"] == 3500 // 3


def test_weekly_buckets_are_whole_iso_weeks(alice):
    expense(alice, 1000, "2026-11-02")  # Monday
    expense(alice, 3000, "2026-11-01")  # Sunday → previous week
    t = alice.ok("GET", "/analytics/totals", params={"granularity": "week", "from": "2026-10-28"})
    assert [(b["start"], b["end"], b["total_paise"], b["is_partial"]) for b in t["buckets"]] == [
        ("2026-10-26", "2026-11-01", 3000, False),
        ("2026-11-02", "2026-11-08", 1000, True),
    ]
    assert t["average_per_bucket_paise"] == 3000  # complete weeks only


def test_monthly_default_and_filters(alice):
    expense(alice, 1000, "2026-06-15")
    expense(alice, 2000, "2026-11-02", TRANSPORT)
    expense(alice, 4000, "2026-11-03", SHOPPING, kind="one_off")
    t = alice.ok("GET", "/analytics/totals", params={"granularity": "month"})
    assert [b["start"] for b in t["buckets"]] == [f"2026-{m:02d}-01" for m in range(6, 12)]
    assert t["buckets"][0]["total_paise"] == 1000 and t["buckets"][-1]["is_partial"]
    params = {"granularity": "month", "kind": "variable"}
    assert alice.ok("GET", "/analytics/totals", params=params)["total_paise"] == 3000
    params = {"granularity": "month", "category_id": TRANSPORT}
    assert alice.ok("GET", "/analytics/totals", params=params)["total_paise"] == 2000


def test_cycle_granularity_follows_custom_start_day(alice):
    alice.ok("PATCH", "/me", json={"cycle_start_day": 25})
    expense(alice, 700, "2026-10-24")
    expense(alice, 900, "2026-10-25")
    t = alice.ok("GET", "/analytics/totals", params={"granularity": "cycle", "from": "2026-10-01"})
    assert [(b["start"], b["end"], b["total_paise"]) for b in t["buckets"]] == [
        ("2026-09-25", "2026-10-24", 700),
        ("2026-10-25", "2026-11-24", 900),
    ]


def test_totals_validation(alice):
    r = alice.get("/analytics/totals", params={"from": "2026-11-04", "to": "2026-11-01"})
    assert error_code(r) == "bad_range"
    assert (
        error_code(alice.get("/analytics/totals", params={"from": "2020-01-01"}))
        == "range_too_long"
    )
    assert alice.get("/analytics/totals", params={"granularity": "year"}).status_code == 422


# ---------- categories vs limits ----------


def test_category_totals_current_and_previous_cycle(alice, app):
    seed = {"profile": "young_professional", "months": 3, "seed": 9}
    alice.ok("POST", "/demo/seed", 201, json=seed)
    cur = alice.ok("GET", "/analytics/categories")
    prev = alice.ok("GET", "/analytics/categories", params={"cycle_offset": -1})
    assert (prev["cycle_start"], prev["cycle_end"]) == ("2026-10-01", "2026-10-31")
    assert prev["budget_paise"] == 4_500_000  # the plan in force back then
    assert prev["total_paise"] == sum(c["spent_paise"] for c in prev["categories"])
    october = (
        datetime(2026, 9, 30, 18, 30, tzinfo=UTC),
        datetime(2026, 10, 31, 18, 30, tzinfo=UTC),
    )
    with app.state.session_factory() as db:
        oct_total = sum(
            e.amount_paise
            for e in db.scalars(select(Expense))
            if october[0] <= e.spent_at < october[1]
        )
    assert prev["total_paise"] == oct_total
    food = next(c for c in prev["categories"] if c["name"] == "Food")
    assert food["limit_paise"] == 900_000
    assert cur["cycle_start"] == "2026-11-01"
    assert alice.get("/analytics/categories", params={"cycle_offset": 1}).status_code == 422


def test_category_totals_empty(alice):
    out = alice.ok("GET", "/analytics/categories")
    assert out["categories"] == [] and out["total_paise"] == 0 and out["budget_paise"] is None


# ---------- this cycle vs previous cycle at the same day ----------


def test_compare_uses_same_day_of_cycle(alice):
    expense(alice, 10_000, "2026-10-03")  # within October's first 4 days
    expense(alice, 99_000, "2026-10-10")  # later in October → not in the fair comparison
    expense(alice, 15_000, "2026-11-02")
    expense(alice, 5_000, "2026-11-04", TRANSPORT)
    c = alice.ok("GET", "/analytics/compare")
    assert c["day_of_cycle"] == 4
    assert (c["previous_start"], c["previous_through"]) == ("2026-10-01", "2026-10-04")
    assert (c["current_paise"], c["previous_paise"]) == (20_000, 10_000)
    assert c["change_paise"] == 10_000 and c["change_ratio"] == 1.0
    assert c["previous_full_cycle_paise"] == 109_000
    assert c["by_kind"]["variable"] == {"current": 20_000, "previous": 10_000}
    assert [(d["name"], d["change_paise"]) for d in c["by_category"]] == [
        ("Food", 5_000),
        ("Transport", 5_000),
    ]
    points = c["cumulative"]
    assert len(points) == 31  # October has 31 days
    assert points[3] == {"day": 4, "current_paise": 20_000, "previous_paise": 10_000}
    assert points[4]["current_paise"] is None and points[9]["previous_paise"] == 109_000
    assert points[30] == {"day": 31, "current_paise": None, "previous_paise": 109_000}


def test_compare_against_shorter_february(alice, clock):
    clock.set(datetime(2027, 3, 30, 6, 30, tzinfo=UTC))
    alice.relogin()
    expense(alice, 1_000, "2027-02-28")
    c = alice.ok("GET", "/analytics/compare")
    assert c["day_of_cycle"] == 30
    assert c["previous_through"] == "2027-02-28"  # clamped to February's last day
    assert c["previous_paise"] == 1_000
    assert c["cumulative"][28]["previous_paise"] is None  # day 29: February is over


def test_compare_empty_and_first_day(alice, clock):
    clock.set(datetime(2026, 11, 1, 2, 30, tzinfo=UTC))
    c = alice.ok("GET", "/analytics/compare")
    assert c["day_of_cycle"] == 1
    assert c["current_paise"] == c["previous_paise"] == 0
    assert c["change_ratio"] is None and c["by_category"] == []
