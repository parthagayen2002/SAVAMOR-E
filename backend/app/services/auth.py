"""Registration, login and refresh-token rotation.

Refresh tokens are opaque, stored as SHA-256 hashes, single-use and rotated on every refresh.
Presenting an already-rotated token is treated as theft: every session of that user is revoked.
A token that was signed out rather than rotated is just refused.
(The mobile client must therefore refresh single-flight — one refresh in flight at a time.)
"""

from datetime import datetime, timedelta
from functools import lru_cache

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import Settings
from app.errors import Conflict, Invalid, Unauthorized
from app.models import RefreshToken, User
from app.schemas.auth import ChangePasswordIn, LoginIn, RecoverIn, RegisterIn, TokenPair
from app.security import (
    create_access_token,
    hash_password,
    hash_refresh_token,
    new_recovery_key,
    new_refresh_token,
    normalize_recovery_key,
    verify_password,
)
from app.services import throttle


@lru_cache(maxsize=4)
def _dummy_hash(rounds: int) -> str:
    return hash_password("timing-equaliser", rounds)


def issue_tokens(
    db: Session, user: User, settings: Settings, now: datetime
) -> tuple[TokenPair, RefreshToken]:
    access, expires_in = create_access_token(user.id, settings, now)
    raw_refresh = new_refresh_token()
    record = RefreshToken(
        user_id=user.id,
        token_hash=hash_refresh_token(raw_refresh),
        created_at=now,
        expires_at=now + timedelta(days=settings.refresh_token_ttl_days),
    )
    db.add(record)
    db.flush()
    pair = TokenPair(access_token=access, refresh_token=raw_refresh, expires_in=expires_in)
    return pair, record


def _set_new_key(user: User, settings: Settings) -> str:
    """Replaces the user's recovery key; the old one stops working. Returns the key to show."""
    key = new_recovery_key()
    user.recovery_key_hash = hash_password(normalize_recovery_key(key), settings.bcrypt_rounds)
    return key


def register(db: Session, data: RegisterIn, settings: Settings, now: datetime):
    email = data.email.strip().lower()
    if db.scalar(select(User.id).where(User.email == email)) is not None:
        raise Conflict("An account with this email already exists", code="email_taken")
    user = User(
        email=email,
        password_hash=hash_password(data.password, settings.bcrypt_rounds),
        display_name=data.display_name,
        timezone=data.timezone,
    )
    key = _set_new_key(user, settings)
    db.add(user)
    try:
        db.flush()
    except IntegrityError as exc:  # concurrent registration with the same email
        db.rollback()
        raise Conflict("An account with this email already exists", code="email_taken") from exc
    tokens, _ = issue_tokens(db, user, settings, now)
    db.commit()
    return user, tokens, key


def recover(db: Session, data: RecoverIn, settings: Settings, now: datetime):
    """Forgot password: email + recovery key + new password. Signs every other device out and
    replaces the key. A wrong key, an unknown email and an account without a key all get the
    same answer in about the same time."""
    email = throttle.normal_email(data.email)
    throttle.start_try(db, email, "recover", now)
    user = db.scalar(select(User).where(User.email == email))
    key = normalize_recovery_key(data.recovery_key)
    if user is None or user.recovery_key_hash is None:
        verify_password(key, _dummy_hash(settings.bcrypt_rounds))  # equalise timing
        ok = False
    else:
        ok = verify_password(key, user.recovery_key_hash)
    if not ok:
        raise Unauthorized("Incorrect email or recovery key", code="invalid_recovery")
    user.password_hash = hash_password(data.new_password, settings.bcrypt_rounds)
    new_key = _set_new_key(user, settings)
    revoke_all(db, user.id, now)
    throttle.clear(db, email, "recover")
    throttle.clear(db, email, "login")
    tokens, _ = issue_tokens(db, user, settings, now)
    db.commit()
    return user, tokens, new_key


def login(db: Session, data: LoginIn, settings: Settings, now: datetime):
    email = throttle.normal_email(data.email)
    throttle.start_try(db, email, "login", now)
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        verify_password(data.password, _dummy_hash(settings.bcrypt_rounds))  # equalise timing
        ok = False
    else:
        ok = verify_password(data.password, user.password_hash)
    if not ok:
        raise Unauthorized("Incorrect email or password", code="invalid_credentials")
    throttle.clear(db, email, "login")
    tokens, _ = issue_tokens(db, user, settings, now)
    db.commit()
    return user, tokens


def refresh(db: Session, raw_token: str, settings: Settings, now: datetime) -> TokenPair:
    record = db.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == hash_refresh_token(raw_token))
    )
    if record is None:
        raise Unauthorized("Invalid refresh token", code="refresh_invalid")
    if record.revoked_at is not None and record.replaced_by_id is not None:
        revoke_all(db, record.user_id, now)
        db.commit()
        raise Unauthorized(
            "Refresh token was already used; all sessions have been signed out",
            code="refresh_reused",
        )
    if record.revoked_at is not None:
        # Signed out (logout, a password change, a recovery), not rotated: no sign of theft, so
        # the sessions issued since, such as the device that changed the password, stay.
        raise Unauthorized("Refresh token was signed out", code="refresh_revoked")
    if record.expires_at <= now:
        raise Unauthorized("Refresh token expired", code="refresh_expired")
    user = db.get(User, record.user_id)
    if user is None:  # pragma: no cover - cascade deletes tokens with the user
        raise Unauthorized("Invalid refresh token", code="refresh_invalid")

    tokens, new_record = issue_tokens(db, user, settings, now)
    record.revoked_at = now
    record.replaced_by_id = new_record.id
    db.commit()
    return tokens


def logout(db: Session, raw_token: str, now: datetime) -> None:
    """Idempotent: unknown or already-revoked tokens are ignored."""
    record = db.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == hash_refresh_token(raw_token))
    )
    if record is not None and record.revoked_at is None:
        record.revoked_at = now
        db.commit()


def revoke_all(db: Session, user_id, now: datetime) -> None:
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=now)
    )


def check_password(db: Session, user: User, password: str, now: datetime) -> None:
    """The password check of a signed-in action. It shares the login lock, so a stolen,
    unlocked phone can't guess the password here forever."""
    throttle.start_try(db, user.email, "login", now)
    if not verify_password(password, user.password_hash):
        raise Unauthorized("Incorrect password", code="invalid_credentials")
    throttle.clear(db, user.email, "login")
    db.commit()  # kept even when the action then refuses, e.g. the same password again


def change_password(
    db: Session, user: User, data: ChangePasswordIn, settings: Settings, now: datetime
) -> TokenPair:
    """Signs every other device out; this one gets a fresh pair."""
    check_password(db, user, data.current_password, now)
    if verify_password(data.new_password, user.password_hash):
        raise Invalid("Choose a different password.", code="same_password")
    user.password_hash = hash_password(data.new_password, settings.bcrypt_rounds)
    revoke_all(db, user.id, now)
    tokens, _ = issue_tokens(db, user, settings, now)
    db.commit()
    return tokens


def replace_recovery_key(
    db: Session, user: User, password: str, settings: Settings, now: datetime
) -> str:
    check_password(db, user, password, now)
    key = _set_new_key(user, settings)
    db.commit()
    return key


def delete_account(db: Session, user: User, password: str, now: datetime) -> None:
    check_password(db, user, password, now)
    db.delete(user)
    db.commit()
