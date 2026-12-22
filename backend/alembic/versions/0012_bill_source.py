"""let an expense come from a photographed bill: expense source "bill" (D34)

Only the CHECK constraint on expenses.source changes. "synthetic" stays allowed, as it was
after 0011, so no existing row can break the upgrade.

Downgrade turns bill expenses into hand-entered ones ("manual") before putting the old
constraint back.

Revision ID: 0012
Revises: 0011
Create Date: 2026-12-21 18:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0012"
down_revision: str | None = "0011"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

NAME = "ck_expenses_expense_source"
OLD = ("manual", "nl", "sms", "csv", "recurring", "synthetic")
NEW = (*OLD, "bill")


def _allow(values: tuple[str, ...]) -> None:
    with op.batch_alter_table("expenses") as batch_op:
        batch_op.drop_constraint(op.f(NAME), type_="check")
        batch_op.create_check_constraint(
            op.f(NAME), "source IN (" + ", ".join(f"'{v}'" for v in values) + ")"
        )


def upgrade() -> None:
    _allow(NEW)


def downgrade() -> None:
    expenses = sa.table("expenses", sa.column("source"))
    op.execute(sa.update(expenses).where(expenses.c.source == "bill").values(source="manual"))
    _allow(OLD)
