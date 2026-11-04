from enum import StrEnum

from sqlalchemy import Enum

from app.domain.enums import (  # noqa: F401  (re-exported for models)
    INCOME_FREQUENCIES,
    RECURRING_FREQUENCIES,
    ExpenseKind,
    ExpenseSource,
    Frequency,
)


def str_enum(enum_cls: type[StrEnum], name: str) -> Enum:
    """Portable enum column: VARCHAR + CHECK constraint, storing the enum *values*."""
    return Enum(
        enum_cls,
        name=name,
        native_enum=False,
        create_constraint=True,
        length=20,
        values_callable=lambda e: [m.value for m in e],
        validate_strings=True,
    )
