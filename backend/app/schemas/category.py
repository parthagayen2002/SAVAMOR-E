import uuid
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

from app.schemas.common import OptionalText, OutModel

CategoryName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]
HexColor = Annotated[str, Field(pattern=r"^#[0-9A-Fa-f]{6}$")]


class CategoryOut(OutModel):
    id: uuid.UUID
    name: str
    icon: str | None
    color: str | None
    is_system: bool
    is_archived: bool

    model_config = {"from_attributes": True}


class CategoryCreate(BaseModel):
    name: CategoryName
    icon: OptionalText(40) = None
    color: HexColor | None = None


class CategoryPatch(BaseModel):
    name: CategoryName | None = None
    icon: OptionalText(40) = None
    color: HexColor | None = None
    is_archived: bool | None = None
