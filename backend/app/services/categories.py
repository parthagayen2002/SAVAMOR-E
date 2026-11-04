import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.errors import Conflict, Forbidden, Invalid, NotFound
from app.models import Category, User
from app.models.category import SYSTEM_CATEGORIES
from app.schemas.category import CategoryCreate, CategoryPatch
from app.services.common import patch_values

_SYSTEM_ORDER = {name: i for i, (name, _icon) in enumerate(SYSTEM_CATEGORIES)}


def _visible(user: User):
    return or_(Category.user_id.is_(None), Category.user_id == user.id)


def list_categories(db: Session, user: User, include_archived: bool = False) -> list[Category]:
    stmt = select(Category).where(_visible(user))
    if not include_archived:
        stmt = stmt.where(Category.is_archived.is_(False))
    # System categories first in their canonical order, then the user's own alphabetically.
    rows = db.scalars(stmt).all()
    return sorted(
        rows, key=lambda c: (not c.is_system, _SYSTEM_ORDER.get(c.name, 99), c.name.lower())
    )


def get_usable(db: Session, user: User, category_id: uuid.UUID) -> Category:
    """A category an expense/bill/limit may point at: system or own, and not archived."""
    category = db.get(Category, category_id)
    if category is None or category.user_id not in (None, user.id):
        raise Invalid("Unknown category", code="category_unknown")
    if category.is_archived:
        raise Invalid("Category is archived", code="category_archived")
    return category


def _get_owned(db: Session, user: User, category_id: uuid.UUID) -> Category:
    category = db.get(Category, category_id)
    if category is None or category.user_id not in (None, user.id):
        raise NotFound("Category not found")
    if category.is_system:
        raise Forbidden("Built-in categories can't be changed", code="category_system")
    return category


def _ensure_unique_name(db: Session, user: User, name: str, exclude: uuid.UUID | None = None):
    stmt = select(Category.id).where(
        _visible(user), Category.is_archived.is_(False), func.lower(Category.name) == name.lower()
    )
    if exclude is not None:
        stmt = stmt.where(Category.id != exclude)
    if db.scalar(stmt) is not None:
        raise Conflict(f"A category named '{name}' already exists", code="category_exists")


def create(db: Session, user: User, data: CategoryCreate) -> Category:
    _ensure_unique_name(db, user, data.name)
    category = Category(user_id=user.id, name=data.name, icon=data.icon, color=data.color)
    db.add(category)
    db.commit()
    return category


def update(db: Session, user: User, category_id: uuid.UUID, patch: CategoryPatch) -> Category:
    category = _get_owned(db, user, category_id)
    values = patch_values(patch, nullable={"icon", "color"})
    becomes_active = values.get("is_archived") is False and category.is_archived
    if "name" in values or becomes_active:
        _ensure_unique_name(db, user, values.get("name", category.name), exclude=category.id)
    for key, value in values.items():
        setattr(category, key, value)
    db.commit()
    return category


def archive(db: Session, user: User, category_id: uuid.UUID) -> None:
    """Categories are archived, never hard-deleted: past expenses keep pointing at them."""
    category = _get_owned(db, user, category_id)
    category.is_archived = True
    db.commit()
