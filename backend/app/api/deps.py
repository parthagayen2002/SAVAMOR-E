from collections.abc import Iterator
from datetime import datetime
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.clock import Clock
from app.config import Settings
from app.errors import Unauthorized
from app.models import User
from app.security import decode_access_token

_bearer = HTTPBearer(auto_error=False)


def get_db(request: Request) -> Iterator[Session]:
    session = request.app.state.session_factory()
    try:
        yield session
    finally:
        session.close()


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_clock(request: Request) -> Clock:
    return request.app.state.clock


def get_rephraser(request: Request):
    """The AI rewording client, or None when the server has it switched off."""
    return request.app.state.rephraser


def get_now(clock: Annotated[Clock, Depends(get_clock)]) -> datetime:
    return clock.now()


DB = Annotated[Session, Depends(get_db)]
AppSettings = Annotated[Settings, Depends(get_settings)]
Now = Annotated[datetime, Depends(get_now)]
Rephraser = Annotated[object | None, Depends(get_rephraser)]


def get_current_user(
    db: DB,
    settings: AppSettings,
    now: Now,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise Unauthorized("Missing bearer token")
    user_id = decode_access_token(credentials.credentials, settings, now)
    if user_id is None:
        raise Unauthorized("Invalid or expired access token", code="token_invalid")
    user = db.get(User, user_id)
    if user is None:
        raise Unauthorized("Account no longer exists", code="token_invalid")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def user_tz(user: User) -> ZoneInfo:
    return ZoneInfo(user.timezone)
