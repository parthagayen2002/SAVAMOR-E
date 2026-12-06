"""GET /analytics/heatmap and /analytics/calendar (Phase 5C). Frozen at Wed 4 Nov 2026 12:00 IST;
the cycle is 1–30 Nov."""

from tests.api.test_forecast import seed
from tests.conftest import BILLS, FOOD, TRANSPORT


def spend(api, amount, when=None, day=None, kind="variable", category=FOOD):
    body = {"amount_paise": amount, "category_id": category, "kind": kind}
    body |= {"spent_at": when} if when else {"spent_on": day}
    return api.ok("POST", "/expenses", 201, json=body)


def test_requires_login(client):
    assert client.get("/api/v1/analytics/heatmap").status_code == 401
    assert client.get("/api/v1/analytics/calendar").status_code == 401


def test_validation(alice):
    for weeks in (0, 53):
        assert alice.get("/analytics/heatmap", params={"weeks": weeks}).status_code == 422
    r = alice.get(
        "/analytics/heatmap", params={"category_id": "00000000-0000-0000-0000-000000000000"}
    )
    assert r.status_code == 422
    for offset in (1, -25):
        assert alice.get("/analytics/calendar", params={"cycle_offset": offset}).status_code == 422


def test_empty(alice):
    h = alice.ok("GET", "/analytics/heatmap")
    assert (h["cells"], h["peak"], h["counted"], h["max_cell_paise"]) == ([], None, 0, 0)
    assert h["by_weekday"] == [0] * 7 and len(h["by_hour"]) == 24
    assert h["headline"].startswith("Add a few more") and h["peak_sentence"] is None
    assert (h["window_start"], h["window_end"]) == ("2026-09-10", "2026-11-04")  # 8 weeks
    c = alice.ok("GET", "/analytics/calendar")
    assert len(c["days"]) == 30 and c["no_spend_days"] == 4 and c["biggest_day"] is None
    assert c["daily_budget_paise"] is None  # no budget yet


def test_hours_use_local_time_and_skip_bills_and_untimed(alice):
    spend(alice, 30_000, when="2026-11-03T19:30:00+05:30")  # Tue 7 pm IST
    spend(alice, 10_000, when="2026-11-03T13:45:00Z")  # 7:15 pm IST, same slot
    spend(alice, 5_000, when="2026-11-02T08:00:00+05:30")  # Mon 8 am
    spend(alice, 99_000, when="2026-11-02T10:00:00+05:30", kind="committed", category=BILLS)
    spend(alice, 7_000, day="2026-11-01")  # no time
    spend(alice, 20_000, when="2026-11-04T09:00:00+05:30", kind="one_off", category=TRANSPORT)
    h = alice.ok("GET", "/analytics/heatmap")
    cells = {(c["weekday"], c["hour"]): (c["total_paise"], c["count"]) for c in h["cells"]}
    assert cells == {(0, 8): (5_000, 1), (1, 19): (40_000, 2), (2, 9): (20_000, 1)}
    assert (h["counted"], h["untimed"], h["total_paise"]) == (4, 1, 65_000)
    assert h["peak"] == {"weekday": 1, "hour": 19, "total_paise": 40_000, "count": 2}
    assert h["max_cell_paise"] == 40_000
    parts = {p["key"]: (p["total_paise"], p["hours"]) for p in h["parts_of_day"]}
    assert parts["evening"] == (40_000, "5 pm–9 pm") and parts["morning"][0] == 25_000
    assert abs(sum(p["share"] for p in h["parts_of_day"]) - 1) < 1e-9
    assert "bills are left out" in h["note"]

    food = alice.ok("GET", "/analytics/heatmap", params={"category_id": FOOD})
    assert food["total_paise"] == 45_000 and food["category_id"] == FOOD


def test_window_in_weeks(alice):
    spend(alice, 1_000, when="2026-10-27T10:00:00+05:30")  # 9 days ago
    one = alice.ok("GET", "/analytics/heatmap", params={"weeks": 1})
    assert one["window_start"] == "2026-10-29" and one["counted"] == 0
    assert alice.ok("GET", "/analytics/heatmap", params={"weeks": 2})["counted"] == 1


def test_a_real_pattern_gets_a_sentence(alice):
    seed(alice, months=3)
    h = alice.ok("GET", "/analytics/heatmap")
    assert h["counted"] >= 10 and h["peak"] is not None
    assert "is when you spend most" in h["headline"]
    assert h["peak_sentence"].startswith("Busiest slot: ")
    assert sum(h["by_weekday"]) == sum(h["by_hour"]) == h["total_paise"]


def test_calendar_days_of_the_cycle(alice):
    spend(alice, 12_000, day="2026-11-02")
    spend(alice, 3_000, when="2026-11-02T20:00:00+05:30")
    spend(alice, 50_000, day="2026-11-03", kind="one_off")
    spend(alice, 1_800_000, day="2026-11-01", kind="committed", category=BILLS)  # rent: left out
    c = alice.ok("GET", "/analytics/calendar")
    assert (c["cycle_start"], c["cycle_end"], c["today"]) == (
        "2026-11-01",
        "2026-11-30",
        "2026-11-04",
    )
    by_day = {d["date"]: d for d in c["days"]}
    assert by_day["2026-11-02"]["total_paise"] == 15_000 and by_day["2026-11-02"]["count"] == 2
    assert by_day["2026-11-01"]["total_paise"] == 0
    assert by_day["2026-11-05"]["future"] and not by_day["2026-11-04"]["future"]
    assert (c["total_paise"], c["max_day_paise"]) == (65_000, 50_000)
    assert (c["no_spend_days"], c["spend_days"]) == (2, 2)
    assert (c["biggest_day"], c["biggest_paise"]) == ("2026-11-03", 50_000)


def test_calendar_daily_budget_sets_bills_aside(alice):
    alice.ok("PUT", "/budget-plans", json={"budget_paise": 3_000_000})
    alice.ok(
        "POST",
        "/recurring-expenses",
        201,
        json={"name": "WiFi", "amount_paise": 600_000, "category_id": BILLS, "due_day": 5},
    )
    c = alice.ok("GET", "/analytics/calendar")
    assert c["daily_budget_paise"] == (3_000_000 - 600_000) // 30  # ₹800 a day
    # October started before this budget took effect, so it has none.
    previous = alice.ok("GET", "/analytics/calendar", params={"cycle_offset": -1})
    assert previous["daily_budget_paise"] is None


def test_calendar_previous_cycle(alice):
    spend(alice, 4_000, day="2026-10-15")
    c = alice.ok("GET", "/analytics/calendar", params={"cycle_offset": -1})
    assert (c["cycle_start"], c["cycle_end"]) == ("2026-10-01", "2026-10-31")
    assert len(c["days"]) == 31 and not any(d["future"] for d in c["days"])
    assert c["no_spend_days"] == 30 and c["biggest_day"] == "2026-10-15"


def test_private(alice, bob):
    spend(alice, 1_000, when="2026-11-03T19:30:00+05:30")
    assert bob.ok("GET", "/analytics/heatmap")["counted"] == 0
    assert bob.ok("GET", "/analytics/calendar")["total_paise"] == 0
