import re

from sqlalchemy import func, select

from app.cli import main as cli_main
from app.config import Settings
from app.models import Expense, Tag
from app.services.demo import scale_limits
from tests.conftest import FOOD, error_code


def seed(api, profile="young_professional", **extra):
    return api.ok("POST", "/demo/seed", 201, json={"profile": profile, **extra})


def all_expenses(api):
    items, cursor = [], None
    while True:
        page = api.ok(
            "GET", "/expenses", params={"limit": 200} | ({"cursor": cursor} if cursor else {})
        )
        items += page["items"]
        cursor = page["next_cursor"]
        if not cursor:
            return items


def test_profiles(alice):
    profiles = alice.ok("GET", "/demo/profiles")
    assert {p["key"] for p in profiles} == {"student", "young_professional"}


def test_seed_creates_labelled_data_across_every_feature(alice):
    result = seed(alice, months=3, seed=7)
    assert result["start"] == "2026-08-01"  # 3 full cycles before the current one
    assert result["end"] == "2026-11-04"
    assert result["expenses"] > 200

    expenses = all_expenses(alice)
    assert len(expenses) == result["expenses"]
    assert all(e["is_synthetic"] and e["source"] == "synthetic" for e in expenses)
    assert {"variable", "committed"} <= {e["kind"] for e in expenses}

    bills = alice.ok("GET", "/recurring-expenses")
    assert len(bills) == 7 and all(b["is_synthetic"] for b in bills)
    assert all(i["is_synthetic"] for i in alice.ok("GET", "/income-sources"))
    assert all(g["is_synthetic"] for g in alice.ok("GET", "/savings-goals"))
    plan = alice.ok("GET", "/budget-plans/current")
    assert plan["is_synthetic"] and plan["budget_paise"] == 4_500_000
    assert len(plan["category_limits"]) == 4

    cycle = alice.ok("GET", "/cycles/current")
    assert cycle["budget_paise"] == 4_500_000
    assert cycle["income_expected_paise"] == 6_500_000
    paid_rent = [i for i in cycle["committed"]["items"] if i["name"] == "Gym membership"]
    assert paid_rent and paid_rent[0]["status"] == "paid"  # due on the 3rd → paid by today


def test_same_seed_is_reproducible_through_the_api(client, alice, bob):
    seed(alice, seed=11)
    seed(bob, seed=11)
    # Same-minute rows are ordered by random ids, so compare as sorted data.
    strip = lambda items: sorted((e["spent_at"], e["amount_paise"], e["merchant"]) for e in items)  # noqa: E731
    assert strip(all_expenses(alice)) == strip(all_expenses(bob))


def test_reseed_replaces_instead_of_duplicating(alice):
    first = seed(alice, seed=1)
    second = seed(alice, seed=2)
    assert len(all_expenses(alice)) == second["expenses"] != first["expenses"]
    assert len(alice.ok("GET", "/recurring-expenses")) == 7


def test_refuses_accounts_with_real_data(alice):
    alice.ok("POST", "/expenses", 201, json={"amount_paise": 100, "category_id": FOOD})
    r = alice.post("/demo/seed", json={"profile": "student"})
    assert r.status_code == 409
    assert error_code(r) == "account_has_real_data"


def test_wipe_removes_only_synthetic_rows(app, alice):
    seed(alice, profile="student")
    # Real activity after seeding: a manual expense and a real payment of a demo bill.
    real = alice.ok(
        "POST", "/expenses", 201, json={"amount_paise": 4200, "category_id": FOOD, "tags": ["real"]}
    )
    bill = next(b for b in alice.ok("GET", "/recurring-expenses") if b["name"] == "Mobile recharge")
    paid = alice.ok(
        "POST",
        f"/recurring-expenses/{bill['id']}/mark-paid",
        201,
        json={"occurrence_date": "2026-11-12"},
    )

    counts = alice.ok("DELETE", "/demo/data")
    assert counts["expenses"] > 100 and counts["bills"] == 3 and counts["budget_plans"] == 1
    remaining = all_expenses(alice)
    assert {e["id"] for e in remaining} == {real["id"], paid["id"]}
    kept = alice.ok("GET", f"/expenses/{paid['id']}")
    assert kept["recurring_expense_id"] is None and kept["kind"] == "committed"
    assert alice.ok("GET", "/recurring-expenses") == []
    assert alice.ok("GET", "/income-sources") == []
    assert alice.ok("GET", "/savings-goals") == []
    assert alice.ok("GET", "/budget-plans/current") is None
    with app.state.session_factory() as db:  # generator-only tags cleaned up, real tag kept
        assert db.scalars(select(Tag.name)).all() == ["real"]
    assert alice.ok("DELETE", "/demo/data")["expenses"] == 0  # idempotent


def test_seed_uses_the_budget_the_user_chose(alice, bob):
    seed(bob)
    own = bob.ok("GET", "/budget-plans/current")["category_limits"]
    own = {c["category_id"]: c["limit_paise"] for c in own}

    seed(alice, budget_paise=2_250_000)  # half of the profile's own ₹45,000
    plan = alice.ok("GET", "/budget-plans/current")
    assert plan["is_synthetic"] and plan["budget_paise"] == 2_250_000
    limits = {c["category_id"]: c["limit_paise"] for c in plan["category_limits"]}
    assert limits == {k: round(v / 2 / 100) * 100 for k, v in own.items()}
    assert alice.ok("GET", "/cycles/current")["budget_paise"] == 2_250_000


def test_scaled_limits_stay_whole_rupees_and_positive():
    assert scale_limits({"Food": 800_000}, 4_500_000, 3_000_000) == {"Food": 533_300}
    assert scale_limits({"Food": 500_000}, 4_500_000, 100) == {"Food": 100}


def test_seed_validation(alice):
    assert alice.post("/demo/seed", json={"profile": "student", "months": 2}).status_code == 422
    assert alice.post("/demo/seed", json={"profile": "student", "months": 7}).status_code == 422
    assert alice.post("/demo/seed", json={"profile": "ceo"}).status_code == 422
    r = alice.post("/demo/seed", json={"profile": "student", "budget_paise": 0})
    assert r.status_code == 422


def test_cli_seed_and_wipe(db_url, capsys):
    settings = Settings(_env_file=None, database_url=db_url, jwt_secret="x" * 40, bcrypt_rounds=4)
    args = [
        "seed-demo",
        "--email",
        "Demo@Example.com",
        "--password",
        "demo-pass-1",
        "--profile",
        "student",
        "--months",
        "3",
        "--seed",
        "5",
    ]
    assert cli_main(args, settings) == 0
    out = capsys.readouterr().out
    assert "Created account demo@example.com" in out
    assert re.search(
        r"Recovery key: [0-9A-HJKMNP-TV-Z]{4}-[0-9A-HJKMNP-TV-Z]{4}-[0-9A-HJKMNP-TV-Z]{4}", out
    )
    assert cli_main(args, settings) == 0  # existing account → re-seed
    assert cli_main(["seed-demo", "--email", "nobody@example.com"], settings) == 2
    assert cli_main(["wipe-demo", "--email", "demo@example.com"], settings) == 0
    from sqlalchemy import create_engine

    engine = create_engine(db_url)
    with engine.connect() as conn:
        assert conn.scalar(select(func.count()).select_from(Expense)) == 0
    engine.dispose()
