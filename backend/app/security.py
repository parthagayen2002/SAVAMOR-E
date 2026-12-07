import hashlib
import secrets
import uuid
from datetime import datetime, timedelta

import bcrypt
import jwt

from app.config import Settings

BCRYPT_MAX_BYTES = 72  # bcrypt silently ignores bytes beyond this; we reject instead


def hash_password(password: str, rounds: int) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt(rounds)).decode()


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode(), password_hash.encode())
    except ValueError:
        return False


def create_access_token(user_id: uuid.UUID, settings: Settings, now: datetime) -> tuple[str, int]:
    ttl = timedelta(minutes=settings.access_token_ttl_minutes)
    payload = {
        "sub": str(user_id),
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int((now + ttl).timestamp()),
    }
    token = jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)
    return token, int(ttl.total_seconds())


def decode_access_token(token: str, settings: Settings, now: datetime) -> uuid.UUID | None:
    """Returns the user id, or None for any invalid/expired/wrong-type token.

    All time checks use the injected clock, never PyJWT's wall clock, so there is exactly one
    notion of "now" (tests freeze and move it).
    """
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=[settings.jwt_algorithm],
            options={
                "require": ["exp", "iat", "sub", "type"],
                "verify_exp": False,
                "verify_iat": False,
                "verify_nbf": False,
            },
        )
        if payload["type"] != "access" or payload["exp"] <= now.timestamp():
            return None
        return uuid.UUID(payload["sub"])
    except (jwt.PyJWTError, ValueError, KeyError):
        return None


def new_refresh_token() -> str:
    """Opaque, high-entropy token. Only its SHA-256 is stored server-side."""
    return secrets.token_urlsafe(32)


def hash_refresh_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


# Crockford base-32: no I, L, O or U, so a key read aloud or copied by hand is hard to get wrong.
RECOVERY_ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
_LOOKALIKES = str.maketrans({"O": "0", "I": "1", "L": "1"})


def new_recovery_key() -> str:
    """12 random characters (60 bits), shown as XXXX-XXXX-XXXX. Only its bcrypt hash is stored."""
    chars = "".join(secrets.choice(RECOVERY_ALPHABET) for _ in range(12))
    return f"{chars[:4]}-{chars[4:8]}-{chars[8:]}"


def normalize_recovery_key(raw: str) -> str:
    """As people type it: any case, spaces or dashes, O for 0, I or L for 1."""
    return "".join(raw.upper().split()).replace("-", "").translate(_LOOKALIKES)
