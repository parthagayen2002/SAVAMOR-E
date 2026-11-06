"""Unusual spending: robust z-scores per category (PLAN.md §4, "Anomaly detection").

The modified z-score (Iglewicz & Hoaglin) uses the median and the median absolute deviation
(MAD) instead of the mean and standard deviation, so the very outliers we look for cannot drag
the baseline towards themselves:

    z = 0.6745 · (x − median) / MAD          flagged when z > 3.5

When more than half of the baseline is the same value the MAD is 0; then the mean absolute
deviation is used (z = (x − median) / (1.253314 · MeanAD)). If every baseline value is identical
nothing is flagged: "your ₹20 chai cost ₹25 today" is not news.

Only *high* values are flagged (spending more than usual), and only when at least 3× the usual
amount: on skewed amounts a z above 3.5 can be as little as 2× (docs/EVALUATION.md). The
baseline is always data from *before* the thing being judged, so a big purchase never hides
itself.
"""

from collections import defaultdict
from collections.abc import Hashable, Iterable
from dataclasses import dataclass
from datetime import date, timedelta

import numpy as np

THRESHOLD = 3.5
MAD_SCALE = 0.6745
MEANAD_SCALE = 1.253314
TXN_WINDOW_DAYS = 90  # baseline for single purchases
TXN_MIN_HISTORY = 8  # purchases in that category before we judge one
MERCHANT_MIN_HISTORY = 5  # purchases at that shop before the shop becomes the baseline
MIN_RATIO = 3.0  # and at least 3× the usual amount, so "N× your usual" always means something
MIN_EXTRA_PAISE = 10_000  # and at least ₹100 above usual: a ₹60 chai at a ₹20 stall isn't news
DAY_WINDOW_DAYS = 56  # baseline for daily category totals
DAY_MIN_HISTORY = 8  # days with spending in that category


def robust_z(x: float, baseline: Iterable[float]) -> tuple[float | None, float]:
    """(modified z-score of x against the baseline, baseline median). z is None when the
    baseline has no spread at all."""
    h = np.asarray(list(baseline), dtype=float)
    median = float(np.median(h))
    dev = np.abs(h - median)
    mad = float(np.median(dev))
    if mad > 0:
        return MAD_SCALE * (x - median) / mad, median
    mean_ad = float(dev.mean())
    if mean_ad > 0:
        return (x - median) / (MEANAD_SCALE * mean_ad), median
    return None, median


@dataclass(frozen=True)
class Txn:
    key: Hashable  # e.g. the expense id
    day: date
    amount: int  # paise
    category: Hashable
    merchant: str | None = None  # compared case-insensitively


@dataclass(frozen=True)
class TxnFlag:
    txn: Txn
    z: float
    median: float
    ratio: float  # amount ÷ median
    history: int  # purchases in the baseline
    basis: str  # "merchant": vs the same shop · "category": vs the whole category


def _shop(t: Txn) -> str | None:
    return t.merchant.strip().lower() if t.merchant and t.merchant.strip() else None


def transaction_anomalies(
    history: Iterable[Txn],
    candidates: Iterable[Txn],
    window_days: int = TXN_WINDOW_DAYS,
    min_history: int = TXN_MIN_HISTORY,
    threshold: float = THRESHOLD,
    use_merchant: bool = True,
    min_ratio: float = MIN_RATIO,
    min_extra: int = MIN_EXTRA_PAISE,
) -> list[TxnFlag]:
    """Purchases far above the usual amount, judged against the `window_days` days before the
    purchase's day.

    The baseline is the same shop when there are at least 5 earlier purchases there, otherwise
    the whole category. A category mixes very different things (₹20 chai and a ₹600 dinner are
    both Food), so a category baseline alone calls every dinner "unusual"; the shop's own
    history doesn't (docs/EVALUATION.md measures the difference).
    """
    by_category: dict[Hashable, list[Txn]] = defaultdict(list)
    by_shop: dict[tuple[Hashable, str], list[Txn]] = defaultdict(list)
    for t in history:
        by_category[t.category].append(t)
        if (shop := _shop(t)) is not None:
            by_shop[(t.category, shop)].append(t)
    flags = []
    for c in candidates:
        start = c.day - timedelta(days=window_days)

        def before(items: list[Txn], c=c, start=start) -> list[int]:
            return [t.amount for t in items if start <= t.day < c.day]

        shop = _shop(c)
        baseline = before(by_shop[(c.category, shop)]) if use_merchant and shop else []
        basis = "merchant"
        if len(baseline) < MERCHANT_MIN_HISTORY:
            baseline, basis = before(by_category[c.category]), "category"
            if len(baseline) < min_history:
                continue
        z, median = robust_z(c.amount, baseline)
        big = c.amount >= min_ratio * median and c.amount - median >= min_extra
        if z is not None and z > threshold and median > 0 and big:
            flags.append(TxnFlag(c, z, median, c.amount / median, len(baseline), basis))
    return flags


@dataclass(frozen=True)
class DayFlag:
    category: Hashable
    day: date
    total: int
    z: float
    median: float  # a typical day *with* spending in this category
    ratio: float
    history: int


def day_anomalies(
    daily: dict[Hashable, dict[date, int]],
    candidate_days: Iterable[date],
    window_days: int = DAY_WINDOW_DAYS,
    min_history: int = DAY_MIN_HISTORY,
    threshold: float = THRESHOLD,
    min_ratio: float = MIN_RATIO,
    min_extra: int = MIN_EXTRA_PAISE,
) -> list[DayFlag]:
    """Days whose total in a category is far above a typical day *on which you spent in that
    category*. Days with no spending are left out of the baseline: otherwise, for anything you
    buy twice a week, the "typical day" would be ₹0 and every purchase would look unusual."""
    days = list(candidate_days)
    flags = []
    for category, totals in daily.items():
        for d in days:
            x = totals.get(d, 0)
            if x <= 0:
                continue
            start = d - timedelta(days=window_days)
            baseline = [v for day, v in totals.items() if start <= day < d and v > 0]
            if len(baseline) < min_history:
                continue
            z, median = robust_z(x, baseline)
            big = x >= min_ratio * median and x - median >= min_extra
            if z is not None and z > threshold and median > 0 and big:
                flags.append(DayFlag(category, d, x, z, median, x / median, len(baseline)))
    return flags
