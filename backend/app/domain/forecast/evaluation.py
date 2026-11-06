"""Offline evaluation of the forecasting models on synthetic users (docs/FORECASTING.md §4.8).

For every synthetic user the exact production backtest runs twice: on the first 45 days of
history (tier 1, as a user would see it after ~6 weeks) and on the full history (tier 2). Errors
are aggregated per model. Everything is deterministic for a given (profiles, users, days, seed).
"""

import statistics
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import numpy as np

from app.domain.cycle import local_date
from app.domain.enums import ExpenseKind
from app.domain.forecast.backtest import TIER_CONFIG, BacktestResult, run_backtest
from app.domain.forecast.models import BASELINE, MODELS
from app.domain.forecast.series import DailySeries, build_series, tier_for
from app.domain.synthetic.generator import generate

TIER_1_EVAL_DAYS = 45
# Differences below these are floating-point noise, e.g. a weekday average whose 14-day total
# equals the 28-day average exactly.
TIE_PAISE = 1e-3
TIE_SKILL = 1e-9


@dataclass
class ModelAggregate:
    cum_mae: list[float] = field(default_factory=list)  # paise, per user
    rel_error: list[float] = field(default_factory=list)  # cum MAE / mean actual H-day total
    skill: list[float] = field(default_factory=list)  # 1 − MAE / baseline MAE
    bias: list[float] = field(default_factory=list)
    daily_mae: list[float] = field(default_factory=list)
    wins: int = 0  # users where it had the lowest error


@dataclass
class TierReport:
    tier: int
    history_days: int
    horizon: int
    origins_per_user: list[int] = field(default_factory=list)
    models: dict[str, ModelAggregate] = field(default_factory=lambda: defaultdict(ModelAggregate))
    selected: Counter = field(default_factory=Counter)
    reasons: Counter = field(default_factory=Counter)
    mean_actual_total: list[float] = field(default_factory=list)
    zero_share: list[float] = field(default_factory=list)

    @property
    def users(self) -> int:
        return len(self.origins_per_user)


def user_series(profile: str, seed: int, days: int, now: datetime, tz: ZoneInfo) -> DailySeries:
    data = generate(profile, (now - timedelta(days=days)).astimezone(tz).date(), now, tz, seed)
    today = local_date(now, tz)
    return build_series(
        (
            (local_date(e.spent_at, tz), e.amount_paise)
            for e in data.expenses
            if e.kind == ExpenseKind.VARIABLE
        ),
        today,
    )


def _add(report: TierReport, series: DailySeries, result: BacktestResult) -> None:
    h = result.config.horizon
    y = series.values
    actual_totals = [y[o : o + h].sum() for o in result.origins]
    mean_total = float(np.mean(actual_totals))
    report.origins_per_user.append(len(result.origins))
    report.mean_actual_total.append(mean_total)
    report.zero_share.append(float((y == 0).mean()))
    report.selected[result.selected] += 1
    report.reasons[result.reason] += 1
    baseline = result.score(BASELINE).cum_mae
    ok = [s for s in result.scores if s.ok]
    for s in ok:
        agg = report.models[s.name]
        agg.cum_mae.append(s.cum_mae)
        agg.rel_error.append(s.cum_mae / mean_total if mean_total else 0.0)
        agg.skill.append(1 - s.cum_mae / baseline if baseline else 0.0)
        agg.bias.append(s.bias)
        agg.daily_mae.append(s.daily_mae)
    best = min(s.cum_mae for s in ok)
    for s in ok:
        if s.cum_mae <= best + TIE_PAISE:  # ties (identical totals) count as a win for each
            report.models[s.name].wins += 1


def evaluate(
    profiles: list[str], users: int, days: int, seed: int, now: datetime, tz: ZoneInfo
) -> dict[str, list[TierReport]]:
    out: dict[str, list[TierReport]] = {}
    for profile in profiles:
        t1 = TierReport(1, TIER_1_EVAL_DAYS, TIER_CONFIG[1].horizon)
        t2 = TierReport(2, 0, TIER_CONFIG[2].horizon)
        for u in range(users):
            series = user_series(profile, seed + u, days, now, tz)
            head = series.head(TIER_1_EVAL_DAYS)
            _add(t1, head, run_backtest(head.values, head.first_weekday, 1))
            assert tier_for(series.history_days) == 2, "use at least 60 days for tier 2"
            t2.history_days = max(t2.history_days, series.history_days)
            _add(t2, series, run_backtest(series.values, series.first_weekday, 2))
        out[profile] = [t1, t2]
    return out


def _rupees(paise: float) -> str:
    return f"₹{paise / 100:,.0f}"


def _pct(x: float) -> str:
    return f"{x * 100:+.1f}%"


def to_markdown(results: dict[str, list[TierReport]], users: int, days: int, seed: int) -> str:
    lines: list[str] = []
    for profile, reports in results.items():
        for r in reports:
            span = ("first " if r.tier == 1 else "up to ") + str(r.history_days)
            lines += [
                f"### {profile} · tier {r.tier} ({span} days of history, {r.horizon}-day horizon)",
                "",
                f"- Users: {r.users}; origins per user: {min(r.origins_per_user)}–"
                f"{max(r.origins_per_user)}",
                f"- Typical actual {r.horizon}-day variable spend: "
                f"{_rupees(statistics.median(r.mean_actual_total))} (median across users); "
                f"zero-spend days: {statistics.mean(r.zero_share) * 100:.0f}%",
                "",
                "| Rank | Model | Median error of the total | Error as % of actual | "
                "Mean skill vs baseline | Beats baseline | Median bias | Lowest error (users) "
                "| Selected (users) |",
                "|---:|---|---:|---:|---:|---:|---:|---:|---:|",
            ]
            ranked = sorted(
                r.models.items(),
                key=lambda kv: (
                    round(statistics.median(kv[1].cum_mae), 3),
                    MODELS[kv[0]].complexity,
                    kv[0],
                ),
            )
            for i, (name, agg) in enumerate(ranked, 1):
                beats = sum(1 for s in agg.skill if s > TIE_SKILL)
                beats_cell = "—" if name == BASELINE else f"{beats}/{len(agg.skill)}"
                lines.append(
                    f"| {i} | {MODELS[name].display_name} (`{name}`) | "
                    f"{_rupees(statistics.median(agg.cum_mae))} | "
                    f"{statistics.median(agg.rel_error) * 100:.0f}% | "
                    f"{_pct(statistics.mean(agg.skill))} | {beats_cell} | "
                    f"{_rupees(statistics.median(agg.bias))} | {agg.wins} | {r.selected[name]} |"
                )
            reasons = ", ".join(f"{k}: {v}" for k, v in sorted(r.reasons.items()))
            lines += ["", f"Selection reasons: {reasons}.", ""]
    header = [
        f"Generated by `uv run python -m app.cli evaluate-forecasts --users {users} "
        f"--days {days} --seed {seed}`. Same command, same numbers.",
        "",
    ]
    return "\n".join(header + lines)
