import uuid

from sqlalchemy import Boolean, ForeignKey, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, TimestampMixin

# System categories (user_id IS NULL). IDs are uuid5-derived so they are identical in every
# database; the initial migration seeds exactly this list (duplicated there on purpose so the
# migration never depends on app code that may change later).
CATEGORY_NAMESPACE = uuid.UUID("5b1f3c3e-8a8e-4d55-9a57-3f1c1c0f6a01")
SYSTEM_CATEGORIES: list[tuple[str, str]] = [
    ("Food", "utensils"),
    ("Transport", "bus"),
    ("Shopping", "shopping-bag"),
    ("Entertainment", "clapperboard"),
    ("Education", "graduation-cap"),
    ("Bills & subscriptions", "receipt"),
    ("Healthcare", "heart-pulse"),
    ("Travel", "plane"),
    ("Other", "circle-ellipsis"),
]


def system_category_id(name: str) -> uuid.UUID:
    return uuid.uuid5(CATEGORY_NAMESPACE, name)


class Category(TimestampMixin, Base):
    __tablename__ = "categories"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(50))
    icon: Mapped[str | None] = mapped_column(String(40))  # lucide icon name
    color: Mapped[str | None] = mapped_column(String(9))  # NULL → app palette decides
    is_archived: Mapped[bool] = mapped_column(Boolean, default=False)

    @property
    def is_system(self) -> bool:
        return self.user_id is None
