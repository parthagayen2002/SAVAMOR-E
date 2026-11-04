from typing import Annotated, Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StringConstraints,
)

MAX_PAISE = 10_000_000_000  # ₹10 crore: a sanity bound, not a business rule

Paise = Annotated[int, Field(gt=0, le=MAX_PAISE, description="Amount in paise (₹1 = 100)")]
NonNegativePaise = Annotated[int, Field(ge=0, le=MAX_PAISE)]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


def _blank_to_none(value: Any) -> Any:
    if isinstance(value, str):
        value = value.strip()
        return value or None
    return value


def OptionalText(max_length: int):  # noqa: N802 - reads like a type
    return Annotated[
        Annotated[str, Field(max_length=max_length)] | None, BeforeValidator(_blank_to_none)
    ]


def _valid_timezone(value: str) -> str:
    try:
        ZoneInfo(value)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ValueError(f"Unknown timezone '{value}'") from exc
    return value


TimezoneName = Annotated[str, StringConstraints(max_length=64), AfterValidator(_valid_timezone)]


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Warning(BaseModel):
    code: str
    message: str
    data: dict[str, Any] = {}
