from tests.conftest import FOOD, error_code

SYSTEM_NAMES = [
    "Food",
    "Transport",
    "Shopping",
    "Entertainment",
    "Education",
    "Bills & subscriptions",
    "Healthcare",
    "Travel",
    "Other",
]


def test_system_categories_listed_in_canonical_order(alice):
    cats = alice.ok("GET", "/categories")
    assert [c["name"] for c in cats] == SYSTEM_NAMES
    assert all(c["is_system"] for c in cats)
    assert cats[0]["id"] == FOOD
    assert cats[0]["icon"] == "utensils"


def test_custom_category_lifecycle(alice):
    chai = alice.ok("POST", "/categories", 201, json={"name": " Chai ", "color": "#AA5500"})
    assert chai["name"] == "Chai"
    assert chai["is_system"] is False
    assert [c["name"] for c in alice.ok("GET", "/categories")][-1] == "Chai"

    renamed = alice.ok("PATCH", f"/categories/{chai['id']}", json={"name": "Chai & snacks"})
    assert renamed["name"] == "Chai & snacks"

    assert alice.delete(f"/categories/{chai['id']}").status_code == 204
    assert "Chai & snacks" not in [c["name"] for c in alice.ok("GET", "/categories")]
    archived = alice.ok("GET", "/categories", params={"include_archived": True})
    assert any(c["id"] == chai["id"] and c["is_archived"] for c in archived)

    restored = alice.ok("PATCH", f"/categories/{chai['id']}", json={"is_archived": False})
    assert restored["is_archived"] is False


def test_names_are_unique_case_insensitively_including_system(alice):
    r = alice.post("/categories", json={"name": "food"})
    assert r.status_code == 409
    assert error_code(r) == "category_exists"
    alice.ok("POST", "/categories", 201, json={"name": "Gym"})
    assert alice.post("/categories", json={"name": "GYM"}).status_code == 409


def test_unarchive_checks_name_collision(alice):
    old = alice.ok("POST", "/categories", 201, json={"name": "Gym"})
    alice.ok("DELETE", f"/categories/{old['id']}", 204)
    alice.ok("POST", "/categories", 201, json={"name": "Gym"})
    r = alice.patch(f"/categories/{old['id']}", json={"is_archived": False})
    assert r.status_code == 409


def test_system_categories_are_read_only(alice):
    r = alice.patch(f"/categories/{FOOD}", json={"name": "Grub"})
    assert r.status_code == 403
    assert error_code(r) == "category_system"
    assert alice.delete(f"/categories/{FOOD}").status_code == 403


def test_archived_category_cannot_be_used(alice):
    gym = alice.ok("POST", "/categories", 201, json={"name": "Gym"})
    alice.ok("DELETE", f"/categories/{gym['id']}", 204)
    r = alice.post("/expenses", json={"amount_paise": 100, "category_id": gym["id"]})
    assert r.status_code == 422
    assert error_code(r) == "category_archived"


def test_color_validation(alice):
    assert alice.post("/categories", json={"name": "X", "color": "red"}).status_code == 422
