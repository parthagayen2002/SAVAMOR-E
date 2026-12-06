"""Trip plan: trips with their own budget, kept apart from the monthly numbers.
Frozen at Wed 4 Nov 2026 12:00 IST."""

from tests.conftest import error_code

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
