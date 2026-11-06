"""Phase 5D: phones registered for push (development/production builds only; Expo Go has no
push on Android). The push itself carries no amounts (app.domain.morning.GENERIC_PUSH_*)."""

import uuid
from datetime import date

from sqlalchemy import Date, ForeignKey, SmallInteger, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, TimestampMixin


class Device(TimestampMixin, Base):
    __tablename__ = "devices"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    token: Mapped[str] = mapped_column(String(200), unique=True)  # ExponentPushToken[…]
    platform: Mapped[str] = mapped_column(String(10))  # android | ios
    morning_hour: Mapped[int | None] = mapped_column(SmallInteger)  # local hour; null = off
    # The phone already scheduled its own (private, detailed) summary up to this day.
    local_until: Mapped[date | None] = mapped_column(Date)
    last_sent_on: Mapped[date | None] = mapped_column(Date)
