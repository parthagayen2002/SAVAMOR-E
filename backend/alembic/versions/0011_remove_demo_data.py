"""remove the demo-data feature: delete every demo row, then the is_synthetic flags (D32)

Every account starts empty now. This deletes the demo data accounts already had, with the rules
the old "Remove demo data" button used: real rows are never touched, a real expense that paid a
demo bill is kept and unlinked from it, links from imports and the wishlist to deleted demo
expenses are cleared, and each affected account's cached backtests, dismissed insights and
now-unused tags are reset. Child rows are handled explicitly rather than left to the database's
ON DELETE rules, so the result is the same on SQLite and Postgres.

Downgrade puts the columns back (all false); the deleted demo rows cannot come back.

Revision ID: 0011
Revises: 0010
Create Date: 2026-12-21 12:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0011"
down_revision: str | None = "0010"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

FLAGGED = ("expenses", "recurring_expenses", "income_sources", "savings_goals", "budget_plans")


def _t(name: str, *columns: str) -> sa.TableClause:
    return sa.table(name, *[sa.column(c) for c in columns])


def upgrade() -> None:
    expenses = _t(
        "expenses", "id", "user_id", "is_synthetic", "recurring_expense_id", "occurrence_date"
    )
    bills = _t("recurring_expenses", "id", "user_id", "is_synthetic")
    flagged = {name: _t(name, "id", "user_id", "is_synthetic") for name in FLAGGED}
    expense_tags = _t("expense_tags", "expense_id", "tag_id")
    tags = _t("tags", "id", "user_id")

    demo_expenses = sa.select(expenses.c.id).where(expenses.c.is_synthetic == sa.true())
    demo_bills = sa.select(bills.c.id).where(bills.c.is_synthetic == sa.true())
    demo_plans = sa.select(flagged["budget_plans"].c.id).where(
        flagged["budget_plans"].c.is_synthetic == sa.true()
    )
    affected = sa.union(
        *[sa.select(t.c.user_id).where(t.c.is_synthetic == sa.true()) for t in flagged.values()]
    ).subquery()
    affected_users = sa.select(affected.c.user_id)

    # Resets for affected accounts, decided before the rows that mark them are gone.
    for name in ("backtest_runs", "insight_dismissals"):
        t = _t(name, "user_id")
        op.execute(sa.delete(t).where(t.c.user_id.in_(affected_users)))
    orphan_tags_of_affected = sa.delete(tags).where(
        tags.c.user_id.in_(affected_users),
        ~sa.exists().where(expense_tags.c.tag_id == tags.c.id),
    )

    # Real expenses that paid a demo bill stay, without the link.
    op.execute(
        sa.update(expenses)
        .where(
            expenses.c.is_synthetic == sa.false(), expenses.c.recurring_expense_id.in_(demo_bills)
        )
        .values(recurring_expense_id=None, occurrence_date=None)
    )
    # What pointed at a demo expense keeps its row and loses the link (ON DELETE SET NULL).
    for table, column in (
        ("import_rows", "expense_id"),
        ("import_rows", "duplicate_of_expense_id"),
        ("wishlist_items", "expense_id"),
    ):
        t = _t(table, column)
        op.execute(sa.update(t).where(t.c[column].in_(demo_expenses)).values({column: None}))
    # Children first (ON DELETE CASCADE), then the demo rows themselves.
    op.execute(sa.delete(expense_tags).where(expense_tags.c.expense_id.in_(demo_expenses)))
    cb = _t("category_budgets", "budget_plan_id")
    op.execute(sa.delete(cb).where(cb.c.budget_plan_id.in_(demo_plans)))
    # Unused tags are judged after the demo expenses' tag links are gone, before the users that
    # mark an account as affected disappear with the flagged rows.
    op.execute(orphan_tags_of_affected)
    for name in FLAGGED:  # expenses before the bills they point at
        t = flagged[name]
        op.execute(sa.delete(t).where(t.c.is_synthetic == sa.true()))

    # A plain DROP COLUMN (SQLite 3.35+ and Postgres), never a batch table rebuild: SQLite ran
    # migrations with foreign keys on when this was written, so dropping the old copy of a table
    # would cascade into its children (category limits, tag links, import and wishlist links) and
    # lose real data. (Since 0012, alembic/env.py turns them off for every SQLite migration.)
    for name in FLAGGED:
        op.execute(f"ALTER TABLE {name} DROP COLUMN is_synthetic")


def downgrade() -> None:
    for name in FLAGGED:
        with op.batch_alter_table(name, schema=None) as batch_op:
            batch_op.add_column(
                sa.Column("is_synthetic", sa.Boolean(), server_default=sa.false(), nullable=False)
            )
