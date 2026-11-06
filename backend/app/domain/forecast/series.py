"""The series every forecast is trained on, and the data tiers (docs/FORECASTING.md §4.1–4.2)."""

import hashlib
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta

import numpy as np

TIER_1_DAYS = 14
TIER_2_DAYS = 60


@dataclass(frozen=True)
class DailySeries:
    """Daily variable spend in paise, zero-filled, from `first` to `last` (yesterday) inclusive."""

    first: date | None
    values: np.ndarray

    @property
    def history_days(self) -> int:
        return len(self.values)

    @property
    def last(self) -> date | None:
        return self.first + timedelta(days=len(self.values) - 1) if self.first else None

    @property
    def first_weekday(self) -> int:
        return self.first.weekday() if self.first else 0

    def day(self, index: int) -> date:
        assert self.first is not None
        return self.first + timedelta(days=index)

    def head(self, days: int) -> "DailySeries":
        """The first `days` days only (used to replay what the app knew on an earlier date)."""
        return DailySeries(self.first if days else None, self.values[:days])

    def fingerprint(self, version: str) -> str:
        h = hashlib.sha256(version.encode())
        h.update((self.first.isoformat() if self.first else "-").encode())
        h.update(self.values.astype(np.int64).tobytes())
        return h.hexdigest()


def build_series(rows: Iterable[tuple[date, int]], today: date) -> DailySeries:
    """Sum `(local_date, paise)` rows of *variable* spending per day.

    The series starts on the first day with variable spending and ends yesterday: today is still
    in progress, so including it would read as an unusually cheap day. Rows dated today or later
    are ignored. Days with no spending are zeros, not gaps.
    """
    last = today - timedelta(days=1)
    totals: dict[date, int] = {}
    for day, paise in rows:
        if day <= last:
            totals[day] = totals.get(day, 0) + paise
    if not totals:
        return DailySeries(None, np.zeros(0))
    first = min(totals)
    n = (last - first).days + 1
    values = np.zeros(n)
    for day, paise in totals.items():
        values[(day - first).days] = paise
    return DailySeries(first, values)


def tier_for(history_days: int) -> int:
    """0: under 14 days (rough estimate only) · 1: 14–59 days · 2: 60+ days."""
    if history_days < TIER_1_DAYS:
        return 0
    return 1 if history_days < TIER_2_DAYS else 2


def unlock_in_days(history_days: int) -> int | None:
    """Days until the next tier unlocks, or None at the top tier."""
    if history_days < TIER_1_DAYS:
        return TIER_1_DAYS - history_days
    if history_days < TIER_2_DAYS:
        return TIER_2_DAYS - history_days
    return None
