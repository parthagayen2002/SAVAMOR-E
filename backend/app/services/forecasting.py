"""Forecast and model leaderboard for one user (docs/FORECASTING.md §4)."""

from dataclasses import dataclass
from datetime import date, datetime, timedelta

import numpy as np
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.domain.cycle import cycle_for, local_date, local_range_to_utc
from app.domain.enums import ExpenseKind
from app.domain.forecast.backtest import BACKTEST_VERSION, run_backtest
from app.domain.forecast.engine import (
    BacktestSummary,
    allowed_badges,
    label_for,
    note_for,
    predict,
)
from app.domain.forecast.models import BASELINE, MODELS
from app.domain.forecast.montecarlo import (
    N_PATHS,
    CycleSimulation,
    RangeSummary,
    seed_for,
    simulate_cycle,
    summarise,
)
from app.domain.forecast.series import DailySeries, build_series, tier_for, unlock_in_days
from app.models import BacktestRun, Expense, User
from app.schemas.forecast import (
    BacktestInfo,
    FanPoint,
    ForecastDay,
    ForecastMeta,
    ForecastOut,
    ForecastRange,
    LeaderboardOut,
    LeaderboardRow,
    RunwayRange,
)
from app.services import cycles, finance
from app.services.expenses import tz_of


def variable_series(db: Session, user: User, today: date) -> DailySeries:
    """Daily *variable* spend from the first such expense up to yesterday (local days)."""
    tz = tz_of(user)
    start_of_today, _ = local_range_to_utc(today, today, tz)
    rows = db.execute(
        select(Expense.spent_at, Expense.amount_paise).where(
            Expense.user_id == user.id,
            Expense.deleted_at.is_(None),
            Expense.kind == ExpenseKind.VARIABLE,
            Expense.spent_at < start_of_today,
        )
    )
    return build_series(((local_date(at, tz), paise) for at, paise in rows), today)


def backtest_summary(
    db: Session, user: User, series: DailySeries, now: datetime
) -> BacktestSummary | None:
    """The cached backtest for exactly this series, computing and storing it if needed.

    Tier 0 has no backtest. Only the latest run per user is kept.
    """
    tier = tier_for(series.history_days)
    if tier == 0:
        return None
    fingerprint = series.fingerprint(f"{BACKTEST_VERSION}:{tier}")
    cached = db.scalar(
        select(BacktestRun).where(
            BacktestRun.user_id == user.id, BacktestRun.data_fingerprint == fingerprint
        )
    )
    if cached is not None:
        return BacktestSummary.from_json(cached.result)

    result = run_backtest(series.values, series.first_weekday, tier)
    summary = BacktestSummary.from_result(result, computed_at=now.isoformat())
    db.execute(delete(BacktestRun).where(BacktestRun.user_id == user.id))
    db.add(
        BacktestRun(
            user_id=user.id,
            data_fingerprint=fingerprint,
            as_of=series.last,
            tier=tier,
            history_days=series.history_days,
            selected_model=summary.selected,
            result=summary.to_json(),
        )
    )
    try:
        db.commit()
    except IntegrityError:  # a concurrent request stored the same run first
        db.rollback()
    return summary


def _meta(
    series: DailySeries, summary: BacktestSummary | None, has_budget: bool = False
) -> ForecastMeta:
    tier = tier_for(series.history_days)
    model = summary.selected if summary else BASELINE
    return ForecastMeta(
        tier=tier,
        label=label_for(tier, series.history_days, summary),
        model=model,
        model_display_name=MODELS[model].display_name,
        allowed_badges=allowed_badges(tier, summary, has_budget),
        history_days=series.history_days,
        unlock_in_days=unlock_in_days(series.history_days),
        as_of=series.last,
        note=note_for(tier, series.history_days, summary),
    )


def leaderboard(db: Session, user: User, now: datetime) -> LeaderboardOut:
    today = local_date(now, tz_of(user))
    series = variable_series(db, user, today)
    summary = backtest_summary(db, user, series, now)
    plan = finance.plan_for_cycle(db, user, cycle_for(today, user.cycle_start_day))
    meta = _meta(series, summary, has_budget=plan is not None)
    if summary is None:
        return LeaderboardOut(
            meta=meta, status="locked", selection_reason=None, backtest=None, models=[]
        )

    baseline = next((s for s in summary.scores if s.name == BASELINE), None)
    rows = []
    rank = 0
    for s in summary.scores:
        spec = MODELS[s.name]
        ok = s.cum_mae is not None
        rank += ok
        skill = None
        if ok and baseline is not None and baseline.cum_mae:
            skill = round(1 - s.cum_mae / baseline.cum_mae, 4)
        rows.append(
            LeaderboardRow(
                name=s.name,
                display_name=spec.display_name,
                description=spec.description,
                rank=rank if ok else None,
                selected=s.name == summary.selected,
                is_baseline=s.name == BASELINE,
                cum_mae_paise=round(s.cum_mae) if ok else None,
                daily_mae_paise=round(s.daily_mae) if s.daily_mae is not None else None,
                bias_paise=round(s.bias) if s.bias is not None else None,
                skill_vs_baseline=skill,
                coverage=round(s.coverage, 4) if s.coverage is not None else None,
                failed=not ok,
            )
        )
    return LeaderboardOut(
        meta=meta,
        status="ok" if summary.reliable else "unreliable",
        selection_reason=summary.reason,
        backtest=BacktestInfo(
            horizon_days=summary.horizon_days,
            min_train_days=summary.min_train_days,
            step_days=summary.step_days,
            n_origins=summary.n_origins,
            reliable=summary.reliable,
            computed_at=summary.computed_at,
        ),
        models=rows,
    )


@dataclass
class CycleOutlook:
    """Everything the forecast and the purchase simulator need about the rest of this cycle."""

    facts: cycles.CycleFacts
    series: DailySeries
    summary: BacktestSummary | None
    meta: ForecastMeta
    days_left: int  # today included
    model_daily: np.ndarray  # the model's full forecast per remaining day (index 0 = today)
    variable_today: int
    seed: int

    @property
    def per_day(self) -> list[int]:
        """Forecast variable spend per remaining day; today's part reduced by what was already
        spent on day-to-day things today."""
        d = self.model_daily
        return [max(0, round(d[0]) - self.variable_today)] + [round(v) for v in d[1:]]

    @property
    def unpaid_bills(self) -> list[tuple[date, int]]:
        return [(b.due_date, b.amount_paise) for b in self.facts.bills if b.status != "paid"]

    @property
    def projected_total(self) -> int:
        f = self.facts
        return f.spent_paise + f.unpaid_bills_paise + sum(self.per_day)

    @property
    def has_range(self) -> bool:
        return "range" in self.meta.allowed_badges

    def simulate(self, extra: list[tuple[date, int]] | None = None) -> CycleSimulation:
        """Monte Carlo of the cycle total; the same seed every call (common random numbers)."""
        return simulate_cycle(
            y=self.series.values,
            first_weekday=self.series.first_weekday,
            tier=self.meta.tier,
            today=self.facts.today,
            days_left=self.days_left,
            model_forecast=self.model_daily,
            variable_today=self.variable_today,
            spent_so_far=self.facts.spent_paise,
            bills=self.unpaid_bills,
            extra=extra or [],
            seed=self.seed,
        )

    @property
    def coverage(self) -> float | None:
        if self.summary is None:
            return None
        score = next((s for s in self.summary.scores if s.name == self.summary.selected), None)
        return round(score.coverage, 4) if score and score.coverage is not None else None


def outlook(db: Session, user: User, now: datetime) -> CycleOutlook:
    f = cycles.facts(db, user, now)
    series = variable_series(db, user, f.today)
    summary = backtest_summary(db, user, series, now)
    meta = _meta(series, summary, has_budget=f.budget_paise is not None)
    days_left = (f.cycle.end - f.today).days + 1
    spent_today = cycles.spent_by_kind(db, user, f.today, f.today)
    return CycleOutlook(
        facts=f,
        series=series,
        summary=summary,
        meta=meta,
        days_left=days_left,
        model_daily=predict(series, meta.model, days_left),
        variable_today=spent_today.get(ExpenseKind.VARIABLE, 0),
        seed=seed_for(user.id, f.today),
    )


def range_out(r: RangeSummary, coverage: float | None) -> ForecastRange:
    held = (
        f" In your own history, ranges like this held the real total {round(coverage * 100)}% "
        "of the time."
        if coverage is not None
        else ""
    )
    return ForecastRange(
        p10_total_paise=r.p10_total,
        p50_total_paise=r.p50_total,
        p90_total_paise=r.p90_total,
        overrun_probability=r.overrun_probability,
        runway=RunwayRange(early=r.runway[0], median=r.runway[1], late=r.runway[2])
        if r.runway
        else None,
        fan=[FanPoint(date=d, p10_paise=a, p50_paise=b, p90_paise=c) for d, a, b, c in r.fan],
        simulations=N_PATHS,
        coverage=coverage,
        note="8 in 10 simulated outcomes end between the low and high case." + held,
    )


def forecast(db: Session, user: User, now: datetime) -> ForecastOut:
    """Point forecast of this cycle's total: spent so far + unpaid bills + forecast day-to-day
    spending for the rest of the cycle (today's part reduced by what was already spent today),
    plus, from tier 1, a Monte Carlo range around it."""
    o = outlook(db, user, now)
    f = o.facts
    per_day = o.per_day
    projected = o.projected_total
    budget = f.budget_paise
    return ForecastOut(
        meta=o.meta,
        cycle_start=f.cycle.start,
        cycle_end=f.cycle.end,
        today=f.today,
        days_left=o.days_left,
        budget_paise=budget,
        spent_paise=f.spent_paise,
        bills_remaining_paise=f.unpaid_bills_paise,
        variable_forecast_paise=sum(per_day),
        projected_total_paise=projected,
        projected_vs_budget_paise=(projected - budget) if budget is not None else None,
        daily=[
            ForecastDay(date=f.today + timedelta(days=i), variable_paise=v)
            for i, v in enumerate(per_day)
        ],
        range=range_out(summarise(o.simulate(), budget), o.coverage) if o.has_range else None,
    )
