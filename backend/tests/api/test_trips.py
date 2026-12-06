"""Trip plan: trips with their own budget, kept apart from the monthly numbers.
Frozen at Wed 4 Nov 2026 12:00 IST."""

from tests.api.test_wishlist import later  # clock.advance + relogin
from tests.conftest import FOOD, error_code

GOA = {
    "name": "Goa",
    "start_date": "2026-11-02",
    "end_date": "2026-11-06",
    "budget_paise": 800_000,
}


def new_trip(api, **extra):
    return api.ok("POST", "/trips", 201, json=GOA | extra)


def test_requires_login(client):
    assert client.get("/api/v1/trips").status_code == 401


def test_create_list_edit_delete(alice):
    trip = new_trip(alice, destination="North Goa")
    assert (trip["days"], trip["spent_paise"], trip["left_paise"]) == (5, 0, 800_000)
    assert trip["destination"] == "North Goa" and trip["expense_count"] == 0
    assert [t["id"] for t in alice.ok("GET", "/trips")] == [trip["id"]]
    edited = alice.ok("PATCH", f"/trips/{trip['id']}", json={"budget_paise": 900_000})
    assert edited["left_paise"] == 900_000
    detail = alice.ok("GET", f"/trips/{trip['id']}")
    assert detail["sections"] == [] and detail["by_kind"] == []
    assert alice.delete(f"/trips/{trip['id']}").status_code == 204
    assert alice.get(f"/trips/{trip['id']}").status_code == 404


def test_list_newest_start_first(alice):
    older = new_trip(alice, name="Pondy", start_date="2026-09-01", end_date="2026-09-03")
    newer = new_trip(alice)
    assert [t["id"] for t in alice.ok("GET", "/trips")] == [newer["id"], older["id"]]


def test_validation(alice):
    r = alice.post("/trips", json=GOA | {"end_date": "2026-11-01"})
    assert r.status_code == 422 and error_code(r) == "end_before_start"
    trip = new_trip(alice)
    r = alice.patch(f"/trips/{trip['id']}", json={"start_date": "2026-11-07"})
    assert r.status_code == 422 and error_code(r) == "end_before_start"
    assert alice.post("/trips", json=GOA | {"name": ""}).status_code == 422
    assert alice.post("/trips", json=GOA | {"name": "x" * 61}).status_code == 422
    assert alice.post("/trips", json=GOA | {"budget_paise": 0}).status_code == 422


def test_other_users_trips_are_404(alice, bob):
    trip = new_trip(alice)
    assert bob.get(f"/trips/{trip['id']}").status_code == 404
    assert bob.patch(f"/trips/{trip['id']}", json={"name": "x"}).status_code == 404
    assert bob.delete(f"/trips/{trip['id']}").status_code == 404
    assert bob.ok("GET", "/trips") == []


def spend(api, trip, amount, day=None, **extra):
    body = {"amount_paise": amount, **({"day": day} if day else {}), **extra}
    return api.ok("POST", f"/trips/{trip['id']}/expenses", 201, json=body)


def test_totals_sections_and_by_kind(alice):
    trip = new_trip(alice)
    spend(alice, trip, 120_000, "2026-10-20", kind="train", note="Booked early")
    spend(alice, trip, 240_000, "2026-11-02", kind="hotel")
    spend(alice, trip, 25_000, "2026-11-02", kind="food")
    spend(alice, trip, 30_000, kind="food")  # no day: today, 4 Nov
    d = alice.ok("GET", f"/trips/{trip['id']}")
    assert (d["spent_paise"], d["left_paise"], d["expense_count"]) == (415_000, 385_000, 4)
    assert [(k["kind_id"], k["total_paise"]) for k in d["by_kind"]] == [
        ("hotel", 240_000),
        ("train", 120_000),
        ("food", 55_000),
    ]
    assert [(s["label"], s["total_paise"]) for s in d["sections"]] == [
        ("Before the trip", 120_000),
        ("Day 1 · Mon 2 Nov", 265_000),
        ("Day 3 · Wed 4 Nov", 30_000),
    ]
    first = d["sections"][0]["expenses"][0]
    assert (first["kind_emoji"], first["kind_name"], first["note"]) == (
        "🚆",
        "Train",
        "Booked early",
    )
    assert d["sections"][2]["date"] == "2026-11-04" and d["sections"][0]["date"] is None
    listed = alice.ok("GET", "/trips")[0]
    assert (listed["spent_paise"], listed["expense_count"]) == (415_000, 4)


def test_edit_expense(alice):
    trip = new_trip(alice)
    e = spend(alice, trip, 5_000, kind="food")
    path = f"/trips/{trip['id']}/expenses/{e['id']}"
    edited = alice.ok("PATCH", path, json={"amount_paise": 7_000, "kind": "cab", "note": "Auto"})
    assert (edited["amount_paise"], edited["kind"], edited["note"]) == (7_000, "cab", "Auto")
    r = alice.patch(path, json={"day": "2026-11-05"})
    assert r.status_code == 422 and error_code(r) == "future_date"


def test_future_date_refused(alice):
    trip = new_trip(alice)
    r = alice.post(f"/trips/{trip['id']}/expenses", json={"amount_paise": 100, "day": "2026-11-05"})
    assert r.status_code == 422 and error_code(r) == "future_date"


def test_today_is_the_users_local_day(alice, clock):
    trip = new_trip(alice)
    later(alice, clock, hours=12, minutes=30)  # 19:00 UTC = 00:30 IST on 5 Nov
    assert spend(alice, trip, 100, "2026-11-05")["day"] == "2026-11-05"
    assert spend(alice, trip, 100)["day"] == "2026-11-05"


def test_today_somewhere_on_earth_is_accepted(alice, clock):
    """Abroad, the phone's today can be ahead of the profile's: 17:00 UTC on 4 Nov is
    already 5 Nov in Auckland (UTC+13). The latest today anywhere is UTC+14."""
    trip = new_trip(alice)
    later(alice, clock, hours=10, minutes=30)  # 17:00 UTC = 22:30 IST, still 4 Nov
    assert spend(alice, trip, 100, "2026-11-05")["day"] == "2026-11-05"
    r = alice.post(f"/trips/{trip['id']}/expenses", json={"amount_paise": 100, "day": "2026-11-06"})
    assert r.status_code == 422 and error_code(r) == "future_date"


def test_over_budget_left_is_negative(alice):
    trip = new_trip(alice, budget_paise=10_000)
    spend(alice, trip, 16_000, kind="food")
    assert alice.ok("GET", "/trips")[0]["left_paise"] == -6_000


def test_shrinking_trip_moves_expense_to_after(alice):
    trip = new_trip(alice)
    spend(alice, trip, 30_000, "2026-11-04")
    alice.ok("PATCH", f"/trips/{trip['id']}", json={"end_date": "2026-11-03"})
    d = alice.ok("GET", f"/trips/{trip['id']}")
    assert [s["label"] for s in d["sections"]] == ["After the trip"]
    assert d["spent_paise"] == 30_000


def test_delete_and_undo(alice):
    trip = new_trip(alice)
    e = spend(alice, trip, 5_000)
    assert alice.delete(f"/trips/{trip['id']}/expenses/{e['id']}").status_code == 204
    assert alice.ok("GET", f"/trips/{trip['id']}")["spent_paise"] == 0
    assert alice.ok("GET", "/trips")[0]["expense_count"] == 0
    alice.ok("POST", f"/trips/{trip['id']}/expenses/{e['id']}/restore")
    alice.ok("POST", f"/trips/{trip['id']}/expenses/{e['id']}/restore")  # idempotent
    assert alice.ok("GET", f"/trips/{trip['id']}")["spent_paise"] == 5_000


def test_expense_must_belong_to_the_trip(alice, bob):
    goa, pondy = new_trip(alice), new_trip(alice, name="Pondy")
    e = spend(alice, goa, 5_000)
    assert alice.delete(f"/trips/{pondy['id']}/expenses/{e['id']}").status_code == 404
    assert bob.delete(f"/trips/{goa['id']}/expenses/{e['id']}").status_code == 404
    assert bob.post(f"/trips/{goa['id']}/expenses", json={"amount_paise": 1}).status_code == 404


def test_custom_kinds(alice, bob):
    surf = alice.ok("POST", "/trip-kinds", 201, json={"name": "Surfing", "emoji": "🏄"})
    kinds = alice.ok("GET", "/trip-kinds")
    assert [k["id"] for k in kinds][:9] == [
        "train",
        "bus",
        "flight",
        "cab",
        "hotel",
        "food",
        "tickets",
        "shopping",
        "other",
    ]
    assert kinds[9] == {"id": surf["id"], "name": "Surfing", "emoji": "🏄", "custom": True}
    assert bob.ok("GET", "/trip-kinds")[9:] == []
    for name in ("surfing", "Train"):
        r = alice.post("/trip-kinds", json={"name": name, "emoji": "🙂"})
        assert r.status_code == 409 and error_code(r) == "kind_exists"
    assert alice.post("/trip-kinds", json={"name": "X", "emoji": ""}).status_code == 422
    assert alice.post("/trip-kinds", json={"name": "X", "emoji": "abcdefghi"}).status_code == 422
    family = alice.ok("POST", "/trip-kinds", 201, json={"name": "Family", "emoji": "👨‍👩‍👧"})
    assert family["emoji"] == "👨‍👩‍👧"

    trip = new_trip(alice)
    kept = spend(alice, trip, 90_000, custom_kind_id=surf["id"])
    assert (kept["kind_name"], kept["kind_emoji"]) == ("Surfing", "🏄")
    gone = spend(alice, trip, 10_000, custom_kind_id=surf["id"])
    alice.delete(f"/trips/{trip['id']}/expenses/{gone['id']}")
    assert alice.ok("GET", f"/trips/{trip['id']}")["by_kind"][0]["kind_id"] == surf["id"]

    assert bob.delete(f"/trip-kinds/{surf['id']}").status_code == 404
    assert alice.delete(f"/trip-kinds/{surf['id']}").status_code == 204
    restored = alice.ok("POST", f"/trips/{trip['id']}/expenses/{gone['id']}/restore")
    assert (restored["kind"], restored["custom_kind_id"], restored["kind_name"]) == (
        "other",
        None,
        "Other",
    )
    assert alice.ok("GET", f"/trips/{trip['id']}")["by_kind"] == [
        {"kind_id": "other", "name": "Other", "emoji": "➕", "total_paise": 100_000}
    ]


def test_unknown_kind(alice, bob):
    trip = new_trip(alice)
    path = f"/trips/{trip['id']}/expenses"
    assert alice.post(path, json={"amount_paise": 100, "kind": "boat"}).status_code == 422
    bobs = bob.ok("POST", "/trip-kinds", 201, json={"name": "Bob's", "emoji": "🎯"})
    r = alice.post(path, json={"amount_paise": 100, "custom_kind_id": bobs["id"]})
    assert r.status_code == 422 and error_code(r) == "kind_unknown"


def test_trip_money_stays_separate(alice):
    """Every screen that shows the month reads the same before and after trip spending."""
    alice.ok("PUT", "/budget-plans", json={"budget_paise": 3_000_000})
    alice.ok("POST", "/expenses", 201, json={"amount_paise": 18_000, "category_id": FOOD})
    paths = [
        "/dashboard",
        "/expenses",
        "/cycles/current",
        "/budget-plans/current",
        "/summary/morning",
        "/analytics/totals",
        "/analytics/categories",
        "/analytics/calendar",
        "/analytics/heatmap",
        "/analytics/compare",
        "/forecast/current",
        "/insights",
    ]

    def month():
        reads = {p: alice.ok("GET", p) for p in paths}
        reads["simulate"] = alice.ok("POST", "/simulate/purchase", json={"price_paise": 250_000})
        reads["export"] = alice.get("/expenses/export.csv").text
        return reads

    before = month()
    trip = new_trip(alice)
    spend(alice, trip, 120_000, "2026-10-20", kind="train")
    spend(alice, trip, 30_000, kind="food")
    assert month() == before


def test_demo_wipe_keeps_trips(alice):
    trip = new_trip(alice)
    spend(alice, trip, 5_000)
    alice.ok("DELETE", "/demo/data")
    assert alice.ok("GET", f"/trips/{trip['id']}")["spent_paise"] == 5_000
