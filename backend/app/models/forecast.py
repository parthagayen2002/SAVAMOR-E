import uuid
from datetime import date

from sqlalchemy import JSON, Date, ForeignKey, Integer, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, TimestampMixin


class BacktestRun(TimestampMixin, Base):
    """Cached backtest/leaderboard for one user's spending history (docs/FORECASTING.md §4.5).

    Keyed by a fingerprint of the exact daily series plus the backtest version, so it is reused
    until the history changes: normally once a day, when yesterday joins the series, or sooner if
    past expenses are edited. Only the latest run per user is kept.
    """

    __tablename__ = "backtest_runs"
    __table_args__ = (UniqueConstraint("user_id", "data_fingerprint"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    data_fingerprint: Mapped[str] = mapped_column(String(64))
    as_of: Mapped[date] = mapped_column(Date)  # last day in the series (yesterday at run time)
    tier: Mapped[int] = mapped_column(Integer)
    history_days: Mapped[int] = mapped_column(Integer)
    selected_model: Mapped[str] = mapped_column(String(40))
    result: Mapped[dict] = mapped_column(JSON)
