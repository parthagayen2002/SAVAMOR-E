import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.schemas.common import OptionalText, TimezoneName
from app.security import BCRYPT_MAX_BYTES


def _check_password(value: str) -> str:
    if len(value.encode()) > BCRYPT_MAX_BYTES:
        raise ValueError(f"Password must be at most {BCRYPT_MAX_BYTES} bytes")
    return value


class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    display_name: OptionalText(100) = None
    timezone: TimezoneName = "Asia/Kolkata"

    _password = field_validator("password")(_check_password)


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class RefreshIn(BaseModel):
    refresh_token: str = Field(min_length=16, max_length=256)


class UserOut(BaseModel):
    id: uuid.UUID
    email: str
    display_name: str | None
    currency: str
    timezone: str
    cycle_start_day: int
    is_demo: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int = Field(description="Access token lifetime in seconds")


class AuthOut(TokenPair):
    user: UserOut


class UserPatch(BaseModel):
    display_name: OptionalText(100) = None
    timezone: TimezoneName | None = None
    cycle_start_day: int | None = Field(default=None, ge=1, le=31)


class DeleteAccountIn(BaseModel):
    password: str = Field(min_length=1, max_length=128)
