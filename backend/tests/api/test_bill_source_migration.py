"""Migration 0012 lets an expense come from a photographed bill (source "bill", D34). Downgrading
turns those expenses into hand-entered ones, so the older code can still read them. On SQLite the
change rebuilds the expenses table, which must not lose the rows that point at it."""

import uuid
from datetime import UTC, datetime

import pytest
import sqlalchemy as sa
from alembic import command

from app.models.category import system_category_id
from tests.conftest import alembic_config

NOW = datetime(2026, 12, 1, 6, 30, tzinfo=UTC)
WHEN = sa.DateTime(timezone=True)
USERS = sa.table(
    "users",
    *[sa.column(c) for c in ("email", "password_hash", "currency", "timezone", "cycle_start_day")],
    sa.column("id", sa.Uuid),
    *[sa.column(c, WHEN) for c in ("created_at", "updated_at")],
)
EXPENSES = sa.table(
    "expenses",
    *[sa.column(c) for c in ("amount_paise", "time_known", "kind", "source")],
    *[sa.column(c, sa.Uuid) for c in ("id", "user_id", "category_id")],
    *[sa.column(c, WHEN) for c in ("spent_at", "created_at", "updated_at")],
)

TAGS = sa.table(
    "tags",
    sa.column("name"),
    *[sa.column(c, sa.Uuid) for c in ("id", "user_id")],
    *[sa.column(c, WHEN) for c in ("created_at", "updated_at")],
)
EXPENSE_TAGS = sa.table("expense_tags", *[sa.column(c, sa.Uuid) for c in ("expense_id", "tag_id")])


def add_expense(conn, user: uuid.UUID, source: str) -> uuid.UUID:
    expense = uuid.uuid4()
    conn.execute(
        sa.insert(EXPENSES).values(
            id=expense,
            user_id=user,
            category_id=system_category_id("Food"),
            amount_paise=8_500,
            time_known=False,
            kind="variable",
            source=source,
            spent_at=NOW,
            created_at=NOW,
            updated_at=NOW,
        )
    )
    return expense


def test_bill_source_upgrade_and_downgrade(databases):
    url = databases.new()
    cfg = alembic_config(url)
    command.upgrade(cfg, "head")
    engine = sa.create_engine(url)
    user = uuid.uuid4()
    with engine.begin() as conn:
        conn.execute(
            sa.insert(USERS).values(
                id=user,
                email="bill@example.com",
                password_hash="x",
                currency="INR",
                timezone="Asia/Kolkata",
                cycle_start_day=1,
                created_at=NOW,
                updated_at=NOW,
            )
        )
        from_bill = add_expense(conn, user, "bill")
        typed = add_expense(conn, user, "nl")
        tag = uuid.uuid4()
        conn.execute(
            sa.insert(TAGS).values(id=tag, user_id=user, name="goa", created_at=NOW, updated_at=NOW)
        )
        conn.execute(sa.insert(EXPENSE_TAGS).values(expense_id=typed, tag_id=tag))

    command.downgrade(cfg, "0011")
    with engine.connect() as conn:
        sources = dict(conn.execute(sa.select(EXPENSES.c.id, EXPENSES.c.source)).all())
        links = conn.execute(sa.select(EXPENSE_TAGS.c.expense_id, EXPENSE_TAGS.c.tag_id)).all()
    assert sources == {from_bill: "manual", typed: "nl"}
    assert links == [(typed, tag)]  # the rebuilt table kept its tag links
    with pytest.raises(sa.exc.IntegrityError), engine.begin() as conn:
        add_expense(conn, user, "bill")

    command.upgrade(cfg, "head")
    with engine.begin() as conn:
        add_expense(conn, user, "bill")
        assert conn.execute(sa.select(sa.func.count()).select_from(EXPENSE_TAGS)).scalar() == 1
    engine.dispose()
