import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, UTCDateTime


class InsightDismissal(Base):
    """An insight the user swiped away. Insights themselves are not stored: they are rebuilt
    from the current data on every request (so an edited expense changes them at once), and
    their ids are stable hashes, so a dismissal keeps hiding the same insight."""

    __tablename__ = "insight_dismissals"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    insight_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    dismissed_at: Mapped[datetime] = mapped_column(UTCDateTime)
