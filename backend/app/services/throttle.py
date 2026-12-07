"""Wrong-try lock. Failures are counted per lower-cased email (known or not, so the lock never
reveals which emails have accounts) and per kind: a wrong password can't block recovery.

5 failures of one kind within 15 minutes lock that email for that kind until the oldest of the
latest 5 is 15 minutes old. Refused attempts are not counted. Kept in the database so it holds
across server workers and restarts.

A try is counted as a failure before its password is checked, and committed, so tries sent in
parallel see each other; a right password then clears the count.
"""

import math
from datetime import datetime, timedelta
from typing import Literal

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.errors import TooManyRequests
from app.models import AuthFailure

Kind = Literal["login", "recover"]
WINDOW = timedelta(minutes=15)
MAX_FAILURES = 5


def normal_email(email: str) -> str:
    return email.strip().lower()


def check(db: Session, email: str, kind: Kind, now: datetime) -> None:
    recent = db.scalars(
        select(AuthFailure.at)
        .where(
            AuthFailure.email == normal_email(email),
            AuthFailure.kind == kind,
            AuthFailure.at > now - WINDOW,
        )
        .order_by(AuthFailure.at.desc())
        .limit(MAX_FAILURES)
    ).all()
    if len(recent) >= MAX_FAILURES:
        unlock = recent[MAX_FAILURES - 1] + WINDOW
        raise TooManyRequests(math.ceil((unlock - now).total_seconds()))


def record_failure(db: Session, email: str, kind: Kind, now: datetime) -> None:
    db.execute(delete(AuthFailure).where(AuthFailure.at <= now - WINDOW))
    db.add(AuthFailure(email=normal_email(email), kind=kind, at=now))


def start_try(db: Session, email: str, kind: Kind, now: datetime) -> None:
    """Refuses a locked email; otherwise counts this try before its password is checked."""
    check(db, email, kind, now)
    record_failure(db, email, kind, now)
    db.commit()


def clear(db: Session, email: str, kind: Kind) -> None:
    db.execute(
        delete(AuthFailure).where(
            AuthFailure.email == normal_email(email), AuthFailure.kind == kind
        )
    )
