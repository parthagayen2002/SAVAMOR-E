"""Offline check of the anomaly detector on synthetic users with *planted* anomalies.

For every synthetic user (120 days of history), a few fake purchases are planted in the last
60 days: a real category's typical amount × 3–10. Every day-to-day purchase in those 60 days is
then judged by:

- **MAD** (what the app ships): robust z > 3.5 against the category's previous 90 days;
- **IsolationForest** (scikit-learn), one forest per user and category on log(amount), fitted
  on all 120 days (it even sees the future, which only helps it), flagged when it says
  "outlier" and the amount is above the median, like MAD;
- **IsolationForest, oracle**: the same, but told the true share of planted purchases.

Precision = flagged purchases that really were planted; recall = planted purchases that were
flagged. Deterministic for a given (profiles, users, days, seed). scikit-learn is a dev-only
dependency: this module is imported only by the CLI and its test.
"""

import random
import statistics
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import numpy as np

from app.domain.anomalies import Txn, transaction_anomalies
from app.domain.cycle import local_date
from app.domain.enums import ExpenseKind
from app.domain.synthetic.generator import generate

EVAL_DAYS = 60
PLANTED_PER_USER = 5
FACTOR_RANGE = (3.0, 10.0)
MIN_CATEGORY_TXNS = 20
IF_MIN_TXNS = 8


@dataclass
class Score:
    tp: int = 0
    fp: int = 0
    fn: int = 0

    @property
    def precision(self) -> float:
        return self.tp / (self.tp + self.fp) if self.tp + self.fp else 0.0

    @property
    def recall(self) -> float:
        return self.tp / (self.tp + self.fn) if self.tp + self.fn else 0.0

    @property
    def f1(self) -> float:
        p, r = self.precision, self.recall
        return 2 * p * r / (p + r) if p + r else 0.0

    def add(self, flagged: set, planted: set, judged: set) -> None:
        self.tp += len(flagged & planted)
        self.fp += len(flagged - planted)
        self.fn += len((planted & judged) - flagged)


@dataclass
class ProfileReport:
    users: int = 0
    judged: int = 0
    planted: int = 0
    scores: dict[str, Score] = field(default_factory=lambda: defaultdict(Score))
    false_flags_per_user: dict[str, list[int]] = field(default_factory=lambda: defaultdict(list))


def plant(txns: list[Txn], first_eval_day, last_day, rng: random.Random) -> list[Txn]:
    """Fake purchases at a real shop of a frequent category: that shop's median amount × 3–10
    (an unusually large order where the user normally shops), on random recent days."""
    by_cat: dict = defaultdict(list)
    for t in txns:
        by_cat[t.category].append(t)
    cats = sorted((c for c, v in by_cat.items() if len(v) >= MIN_CATEGORY_TXNS), key=str)
    weights = [len(by_cat[c]) for c in cats]
    span = (last_day - first_eval_day).days
    out = []
    for i in range(PLANTED_PER_USER):
        c = rng.choices(cats, weights)[0]
        model = rng.choice(by_cat[c])
        same_shop = [t.amount for t in by_cat[c] if t.merchant == model.merchant]
        day = first_eval_day + timedelta(days=rng.randint(0, span))
        amount = round(statistics.median(same_shop) * rng.uniform(*FACTOR_RANGE))
        out.append(Txn(("planted", i), day, amount, c, model.merchant))
    return out


def _isolation_forest(txns: list[Txn], judged: list[Txn], contamination, seed: int) -> set:
    from sklearn.ensemble import IsolationForest

    flagged = set()
    by_cat: dict = defaultdict(list)
    for t in txns:
        by_cat[t.category].append(t)
    for cat, items in by_cat.items():
        targets = [t for t in judged if t.category == cat]
        if len(items) < IF_MIN_TXNS or not targets:
            continue
        x = np.log([[t.amount] for t in items])
        forest = IsolationForest(n_estimators=100, contamination=contamination, random_state=seed)
        forest.fit(x)
        median = statistics.median(t.amount for t in items)
        pred = forest.predict(np.log([[t.amount] for t in targets]))
        flagged |= {
            t.key for t, p in zip(targets, pred, strict=True) if p == -1 and t.amount > median
        }
    return flagged


def evaluate(
    profiles: list[str], users: int, days: int, seed: int, now: datetime, tz: ZoneInfo
) -> dict[str, ProfileReport]:
    out = {}
    for profile in profiles:
        report = ProfileReport()
        for u in range(users):
            user_seed = seed + u
            start = (now - timedelta(days=days)).astimezone(tz).date()
            data = generate(profile, start, now, tz, user_seed)
            today = local_date(now, tz)
            real = [
                Txn(i, local_date(e.spent_at, tz), e.amount_paise, e.category, e.merchant)
                for i, e in enumerate(data.expenses)
                if e.kind == ExpenseKind.VARIABLE and local_date(e.spent_at, tz) < today
            ]
            first_eval = today - timedelta(days=EVAL_DAYS)
            rng = random.Random(user_seed * 7919)
            planted = plant(real, first_eval, today - timedelta(days=1), rng)
            txns = real + planted
            judged = [t for t in txns if t.day >= first_eval]
            judged_keys = {t.key for t in judged}
            planted_keys = {t.key for t in planted}
            report.users += 1
            report.judged += len(judged)
            report.planted += len(planted)

            methods = {
                "mad": {f.txn.key for f in transaction_anomalies(txns, judged)},
                "mad_no_ratio": {
                    f.txn.key for f in transaction_anomalies(txns, judged, min_ratio=0, min_extra=0)
                },
                "mad_category": {
                    f.txn.key
                    for f in transaction_anomalies(
                        txns, judged, use_merchant=False, min_ratio=0, min_extra=0
                    )
                },
                "isolation_forest": _isolation_forest(txns, judged, "auto", user_seed),
                "isolation_forest_oracle": _isolation_forest(
                    txns, judged, len(planted) / len(txns), user_seed
                ),
            }
            for name, flagged in methods.items():
                report.scores[name].add(flagged, planted_keys, judged_keys)
                report.false_flags_per_user[name].append(len(flagged - planted_keys))
        out[profile] = report
    return out


LABELS = {
    "mad": "Robust z > 3.5, ≥ 3× and ≥ ₹100 above usual, same shop first · **shipped**",
    "mad_no_ratio": "Robust z > 3.5, same shop first (no 3× / ₹100 rule)",
    "mad_category": "Robust z > 3.5, category only (the original plan)",
    "isolation_forest": "IsolationForest (contamination auto)",
    "isolation_forest_oracle": "IsolationForest (told the true anomaly share)",
}


def to_markdown(results: dict[str, ProfileReport], users: int, days: int, seed: int) -> str:
    lines = [
        f"Generated by `uv run python -m app.cli evaluate-anomalies --users {users} --days {days} "
        f"--seed {seed}`. Same command, same numbers.",
        "",
    ]
    for profile, r in results.items():
        lines += [
            f"### {profile}",
            "",
            f"- Users: {r.users}; purchases judged: {r.judged:,} (last {EVAL_DAYS} days); "
            f"planted anomalies: {r.planted} ({PLANTED_PER_USER} per user, typical amount × "
            f"{FACTOR_RANGE[0]:g}–{FACTOR_RANGE[1]:g})",
            "",
            "| Method | Precision | Recall | F1 | False alarms per user per month |",
            "|---|---:|---:|---:|---:|",
        ]
        for name, s in r.scores.items():
            per_month = statistics.mean(r.false_flags_per_user[name]) * 30 / EVAL_DAYS
            lines.append(
                f"| {LABELS[name]} | {s.precision * 100:.0f}% | {s.recall * 100:.0f}% | "
                f"{s.f1 * 100:.0f}% | {per_month:.1f} |"
            )
        lines.append("")
    lines.append(_note())
    return "\n".join(lines)


def _note() -> str:
    return (
        "IsolationForest is fitted on all 120 days of each category, including the days it is "
        "judging, which favours it."
    )
