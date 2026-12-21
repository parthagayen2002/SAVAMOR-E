"""The demo-data feature is gone (decision D32): every account starts empty, and migration 0011
deletes the demo rows that accounts already had, keeping every real row."""

import uuid
from datetime import UTC, date, datetime

import sqlalchemy as sa
from alembic import command

from app.models.category import system_category_id
from tests.conftest import alembic_config

DEMO_TABLES = ("expenses", "recurring_expenses", "income_sources", "savings_goals", "budget_plans")
NOW = datetime(2026, 12, 1, 6, 30, tzinfo=UTC)
FOOD = system_category_id("Food")
BILLS = system_category_id("Bills & subscriptions")


def test_demo_endpoints_are_gone(alice):
    assert alice.get("/demo/profiles").status_code == 404
    assert alice.post("/demo/seed", json={"profile": "student"}).status_code == 404
    assert alice.delete("/demo/data").status_code == 404


def test_the_api_no_longer_describes_demo_data(app):
    schema = app.openapi()
    assert not [path for path in schema["paths"] if "/demo" in path]
    for name, component in schema["components"]["schemas"].items():
        properties = component.get("properties", {})
        assert "is_synthetic" not in properties, name
        assert "has_synthetic_data" not in properties, name
    assert "synthetic" not in schema["components"]["schemas"]["ExpenseSource"]["enum"]


def test_new_accounts_start_empty(alice):
    home = alice.ok("GET", "/dashboard")
    assert home["budget_paise"] is None
    assert alice.ok("GET", "/expenses")["items"] == []


# --- migration 0011: demo rows that already exist are deleted ---------------------------------

U = sa.Uuid
WHEN = sa.DateTime(timezone=True)
T = {
    "users": sa.table(
        "users",
        *[sa.column(c) for c in ("email", "password_hash", "currency", "timezone")],
        sa.column("id", U),
        sa.column("cycle_start_day"),
        sa.column("created_at", WHEN),
        sa.column("updated_at", WHEN),
    ),
    "expenses": sa.table(
        "expenses",
        *[sa.column(c) for c in ("amount_paise", "time_known", "kind", "source", "is_synthetic")],
        *[sa.column(c, U) for c in ("id", "user_id", "category_id", "recurring_expense_id")],
        sa.column("occurrence_date", sa.Date),
        *[sa.column(c, WHEN) for c in ("spent_at", "created_at", "updated_at")],
    ),
    "recurring_expenses": sa.table(
        "recurring_expenses",
        *[sa.column(c) for c in ("name", "amount_paise", "frequency", "due_day", "is_active")],
        sa.column("is_synthetic"),
        *[sa.column(c, U) for c in ("id", "user_id", "category_id")],
        sa.column("start_date", sa.Date),
        *[sa.column(c, WHEN) for c in ("created_at", "updated_at")],
    ),
    "income_sources": sa.table(
        "income_sources",
        *[sa.column(c) for c in ("name", "amount_paise", "frequency", "is_active", "is_synthetic")],
        *[sa.column(c, U) for c in ("id", "user_id")],
        *[sa.column(c, WHEN) for c in ("created_at", "updated_at")],
    ),
    "savings_goals": sa.table(
        "savings_goals",
        *[sa.column(c) for c in ("name", "target_paise", "monthly_contribution_paise")],
        *[sa.column(c) for c in ("saved_paise", "is_active", "is_synthetic")],
        *[sa.column(c, U) for c in ("id", "user_id")],
        *[sa.column(c, WHEN) for c in ("created_at", "updated_at")],
    ),
    "budget_plans": sa.table(
        "budget_plans",
        sa.column("budget_paise"),
        sa.column("is_synthetic"),
        *[sa.column(c, U) for c in ("id", "user_id")],
        sa.column("effective_from", sa.Date),
        *[sa.column(c, WHEN) for c in ("created_at", "updated_at")],
    ),
    "category_budgets": sa.table(
        "category_budgets",
        *[sa.column(c, U) for c in ("budget_plan_id", "category_id")],
        sa.column("limit_paise"),
    ),
    "tags": sa.table(
        "tags",
        sa.column("name"),
        *[sa.column(c, U) for c in ("id", "user_id")],
        *[sa.column(c, WHEN) for c in ("created_at", "updated_at")],
    ),
    "expense_tags": sa.table("expense_tags", *[sa.column(c, U) for c in ("expense_id", "tag_id")]),
    "backtest_runs": sa.table(
        "backtest_runs",
        *[sa.column(c) for c in ("data_fingerprint", "tier", "history_days", "selected_model")],
        sa.column("result", sa.JSON),
        *[sa.column(c, U) for c in ("id", "user_id")],
        sa.column("as_of", sa.Date),
        *[sa.column(c, WHEN) for c in ("created_at", "updated_at")],
    ),
    "insight_dismissals": sa.table(
        "insight_dismissals",
        sa.column("insight_id"),
        sa.column("user_id", U),
        sa.column("dismissed_at", WHEN),
    ),
    "import_batches": sa.table(
        "import_batches",
        *[sa.column(c) for c in ("source", "status")],
        *[sa.column(c, U) for c in ("id", "user_id")],
        *[sa.column(c, WHEN) for c in ("created_at", "updated_at")],
    ),
    "import_rows": sa.table(
        "import_rows",
        *[sa.column(c) for c in ("position", "raw_text", "kind", "category_source")],
        *[sa.column(c) for c in ("confidence", "status")],
        *[sa.column(c, U) for c in ("id", "batch_id", "user_id", "expense_id")],
        sa.column("duplicate_of_expense_id", U),
    ),
    "wishlist_items": sa.table(
        "wishlist_items",
        *[sa.column(c) for c in ("name", "price_paise", "origin", "status")],
        *[sa.column(c, U) for c in ("id", "user_id", "expense_id")],
        *[sa.column(c, WHEN) for c in ("cooling_until", "created_at", "updated_at")],
    ),
}


def ids(n: int) -> list[uuid.UUID]:
    return [uuid.uuid4() for _ in range(n)]


def stamps() -> dict:
    return {"created_at": NOW, "updated_at": NOW}


def fill_version_0010(conn) -> dict:
    """Ana loaded the demo and then added real data; Ben never had demo data."""
    ana, ben = ids(2)
    demo_bill, real_bill = ids(2)
    demo_spend, demo_paid, real_paid, real_spend, ben_spend = ids(5)
    demo_tag, real_tag = ids(2)
    demo_plan, real_plan, demo_goal, real_goal, demo_income, real_income = ids(6)
    batch, row = ids(2)
    wish = uuid.uuid4()

    def ins(table, *rows):
        conn.execute(sa.insert(T[table]), list(rows))

    ins(
        "users",
        *[
            {
                "id": u,
                "email": f"{u.hex}@example.com",
                "password_hash": "x",
                "currency": "INR",
                "timezone": "Asia/Kolkata",
                "cycle_start_day": 1,
                **stamps(),
            }
            for u in (ana, ben)
        ],
    )
    bill = {"amount_paise": 50_000, "frequency": "monthly", "due_day": 5, "is_active": True}
    bill |= {"category_id": BILLS, "start_date": date(2026, 8, 1), **stamps()}
    ins(
        "recurring_expenses",
        {"id": demo_bill, "user_id": ana, "name": "Demo rent", "is_synthetic": True, **bill},
        {"id": real_bill, "user_id": ana, "name": "Rent", "is_synthetic": False, **bill},
    )

    def spend(i, user, synthetic, bill_id=None, due=date(2026, 11, 5)):
        return {
            "id": i,
            "user_id": user,
            "amount_paise": 25_000,
            "spent_at": NOW,
            "time_known": True,
            "category_id": BILLS if bill_id else FOOD,
            "kind": "committed" if bill_id else "variable",
            "source": "synthetic" if synthetic else "manual",
            "recurring_expense_id": bill_id,
            "occurrence_date": due if bill_id else None,
            "is_synthetic": synthetic,
            **stamps(),
        }

    ins(
        "expenses",
        spend(demo_spend, ana, True),
        spend(demo_paid, ana, True, demo_bill),
        spend(real_paid, ana, False, demo_bill, date(2026, 10, 5)),  # real payment, demo bill
        spend(real_spend, ana, False),
        spend(ben_spend, ben, False),
    )
    ins(
        "tags",
        {"id": demo_tag, "user_id": ana, "name": "demo-only", **stamps()},
        {"id": real_tag, "user_id": ana, "name": "mine", **stamps()},
    )
    ins(
        "expense_tags",
        {"expense_id": demo_spend, "tag_id": demo_tag},
        {"expense_id": demo_spend, "tag_id": real_tag},
        {"expense_id": real_spend, "tag_id": real_tag},
    )
    ins(
        "income_sources",
        *[
            {"id": i, "user_id": ana, "name": "Pay", "amount_paise": 9_00_000, **flag}
            | {"frequency": "monthly", "is_active": True, **stamps()}
            for i, flag in (
                (demo_income, {"is_synthetic": True}),
                (real_income, {"is_synthetic": False}),
            )
        ],
    )
    ins(
        "savings_goals",
        *[
            {"id": i, "user_id": ana, "name": "Goal", "target_paise": 10_000, "saved_paise": 0}
            | {
                "monthly_contribution_paise": 1_000,
                "is_active": True,
                "is_synthetic": s,
                **stamps(),
            }
            for i, s in ((demo_goal, True), (real_goal, False))
        ],
    )
    ins(
        "budget_plans",
        *[
            {"id": i, "user_id": ana, "effective_from": d, "budget_paise": 30_000_00}
            | {"is_synthetic": s, **stamps()}
            for i, d, s in (
                (demo_plan, date(2026, 8, 1), True),
                (real_plan, date(2026, 12, 1), False),
            )
        ],
    )
    ins(
        "category_budgets",
        {"budget_plan_id": demo_plan, "category_id": FOOD, "limit_paise": 5_000_00},
        {"budget_plan_id": real_plan, "category_id": FOOD, "limit_paise": 6_000_00},
    )
    run = {"data_fingerprint": "f", "as_of": date(2026, 11, 4), "tier": 1, "history_days": 90}
    run |= {"selected_model": "ewma", "result": {}, **stamps()}
    ins(
        "backtest_runs",
        {"id": uuid.uuid4(), "user_id": ana, **run},
        {"id": uuid.uuid4(), "user_id": ben, **run},
    )
    ins(
        "insight_dismissals",
        *[{"user_id": u, "insight_id": "spike", "dismissed_at": NOW} for u in (ana, ben)],
    )
    ins(
        "import_batches",
        {"id": batch, "user_id": ana, "source": "sms", "status": "open", **stamps()},
    )
    ins(
        "import_rows",
        {
            "id": row,
            "batch_id": batch,
            "user_id": ana,
            "position": 0,
            "raw_text": "Rs 250 spent",
            "kind": "debit",
            "category_source": "none",
            "confidence": 0.5,
            "status": "duplicate",
            "expense_id": None,
            "duplicate_of_expense_id": demo_spend,
        },
    )
    ins(
        "wishlist_items",
        {
            "id": wish,
            "user_id": ana,
            "name": "Shoes",
            "price_paise": 2_000_00,
            "origin": "manual",
            "status": "bought",
            "expense_id": demo_spend,
            "cooling_until": NOW,
            **stamps(),
        },
    )
    return locals()


def count(conn, table, **where):
    t = T[table]
    query = sa.select(sa.func.count()).select_from(t)
    for column, value in where.items():
        query = query.where(t.c[column] == value)
    return conn.scalar(query)


def test_upgrade_deletes_every_demo_row_and_keeps_real_data(databases):
    url = databases.new()
    cfg = alembic_config(url)
    command.upgrade(cfg, "0010")
    engine = sa.create_engine(url)
    with engine.begin() as conn:
        k = fill_version_0010(conn)

    command.upgrade(cfg, "head")

    with engine.connect() as conn:
        ex = T["expenses"]
        left = set(conn.scalars(sa.select(ex.c.id)))
        assert left == {k["real_paid"], k["real_spend"], k["ben_spend"]}
        link = sa.select(ex.c.recurring_expense_id, ex.c.occurrence_date)
        assert conn.execute(link.where(ex.c.id == k["real_paid"])).one() == (None, None)

        assert set(conn.scalars(sa.select(T["recurring_expenses"].c.id))) == {k["real_bill"]}
        assert set(conn.scalars(sa.select(T["income_sources"].c.id))) == {k["real_income"]}
        assert set(conn.scalars(sa.select(T["savings_goals"].c.id))) == {k["real_goal"]}
        assert set(conn.scalars(sa.select(T["budget_plans"].c.id))) == {k["real_plan"]}
        cb = T["category_budgets"]
        assert set(conn.scalars(sa.select(cb.c.budget_plan_id))) == {k["real_plan"]}

        assert set(conn.scalars(sa.select(T["tags"].c.id))) == {k["real_tag"]}
        et = T["expense_tags"]
        assert conn.execute(sa.select(et.c.expense_id, et.c.tag_id)).all() == [
            (k["real_spend"], k["real_tag"])
        ]

        # Forecast caches and dismissed insights were built on the demo: reset for Ana only.
        assert count(conn, "backtest_runs", user_id=k["ana"]) == 0
        assert count(conn, "backtest_runs", user_id=k["ben"]) == 1
        assert count(conn, "insight_dismissals", user_id=k["ana"]) == 0
        assert count(conn, "insight_dismissals", user_id=k["ben"]) == 1

        # Links to deleted demo expenses are cleared, the rows themselves kept.
        ir = T["import_rows"]
        assert conn.scalar(sa.select(ir.c.duplicate_of_expense_id)) is None
        assert count(conn, "import_rows") == 1
        wl = T["wishlist_items"]
        assert conn.scalar(sa.select(wl.c.expense_id)) is None
        assert count(conn, "wishlist_items") == 1

    inspector = sa.inspect(engine)
    for table in DEMO_TABLES:
        assert "is_synthetic" not in {c["name"] for c in inspector.get_columns(table)}, table
    engine.dispose()
