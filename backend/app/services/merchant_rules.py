"""Shop → category choices the user has confirmed ("Swiggy is Food"), used before any guess."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.parsing.categorize import guess_category, merchant_key
from app.errors import ApiError
from app.models import Category, MerchantRule, User
from app.models.category import system_category_id
from app.services import categories as category_service

MAX_KEY_LENGTH = 60


def _key(name: str | None) -> str | None:
    if not name:
        return None
    key = merchant_key(name)
    return key if 0 < len(key) <= MAX_KEY_LENGTH else None


def learn(db: Session, user: User, name: str | None, category_id: uuid.UUID) -> None:
    """Remember (or update) the category for this shop. The caller commits."""
    key = _key(name)
    if key is None:
        return
    rule = db.scalar(
        select(MerchantRule).where(MerchantRule.user_id == user.id, MerchantRule.pattern == key)
    )
    if rule is None:
        db.add(MerchantRule(user_id=user.id, pattern=key, category_id=category_id, hit_count=1))
    else:
        rule.category_id = category_id
        rule.hit_count += 1
    db.flush()


def resolve(
    db: Session, user: User, name: str | None, *texts: str | None
) -> tuple[Category | None, str]:
    """(category, source): the user's rule for this shop, else a keyword guess, else nothing."""
    key = _key(name)
    if key is not None:
        rule = db.scalar(
            select(MerchantRule).where(MerchantRule.user_id == user.id, MerchantRule.pattern == key)
        )
        if rule is not None:
            try:
                return category_service.get_usable(db, user, rule.category_id), "rule"
            except ApiError:  # archived since: fall through to a guess
                pass
    guess = guess_category(name, *texts)
    if guess is not None:
        return db.get(Category, system_category_id(guess)), "guess"
    return None, "none"
