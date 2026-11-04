from collections.abc import Iterable
from typing import Any

from pydantic import BaseModel

from app.errors import Invalid


def patch_values(patch: BaseModel, *, nullable: Iterable[str] = ()) -> dict[str, Any]:
    """Fields explicitly present in a PATCH body. Explicit null is rejected for non-nullable
    fields instead of being silently ignored."""
    allowed_null = set(nullable)
    values = {name: getattr(patch, name) for name in patch.model_fields_set}
    for name, value in values.items():
        if value is None and name not in allowed_null:
            raise Invalid(f"'{name}' cannot be null", code="null_not_allowed")
    return values
