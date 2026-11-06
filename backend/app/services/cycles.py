"""Facts about the user's current budget cycle, shared by /cycles/current and /dashboard so
both always report the same numbers."""

from dataclasses import dataclass
from datetime import date, datetime
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.domain.cycle import Cycle, cycle_for, local_date, local_range_to_utc
from app.domain.enums import ExpenseKind
from app.models import BudgetPlan, Expense, User
from app.schemas.common import Warning
from app.schemas.finance import CommittedSummary, CycleSummary, SpentByKind
from app.schemas.recurring import OccurrenceOut
from app.services import finance, recurring
from app.services.expenses import tz_of


def spent_by_kind(db: Session, user: User, first: date, last: date) -> dict[ExpenseKind, int]:
    """Totals per kind over local days [first, last]; empty dict if the range is empty."""
    if last < first:
        return {}
    start, end = local_range_to_utc(first, last, tz_of(user))
    rows = db.execute(
        select(Expense.kind, func.coalesce(func.sum(Expense.amount_paise), 0))
        .where(
            Expense.user_id == user.id,
            Expense.deleted_at.is_(None),
            Expense.spent_at >= start,
            Expense.spent_at < end,
        )
        .group_by(Expense.kind)
    )
    return {ExpenseKind(kind): int(total) for kind, total in rows}


@dataclass
class CycleFacts:
    tz: ZoneInfo
    today: date
    cycle: Cycle
    by_kind: dict[ExpenseKind, int]  # whole cycle so far, today included
    spent_paise: int
    spent_today_paise: int
    bills: list[OccurrenceOut]  # every bill occurrence in the cycle, with status
    bills_paid_today_paise: int
    plan: BudgetPlan | None
    income_paise: int | None
    contributions_paise: int
    warnings: list[Warning]

    @property
    def budget_paise(self) -> int | None:
        return self.plan.budget_paise if self.plan else None

    @property
    def spent_before_today_paise(self) -> int:
        return self.spent_paise - self.spent_today_paise

    @property
    def unpaid_bills_paise(self) -> int:
        return sum(b.amount_paise for b in self.bills if b.status != "paid")

    @property
    def paid_bills_paise(self) -> int:
        return sum(b.paid_amount_paise or 0 for b in self.bills if b.status == "paid")

    @property
    def days_elapsed(self) -> int:
        """Complete days of this cycle before today."""
        return self.cycle.days_elapsed_before(self.today)


def facts(db: Session, user: User, now: datetime) -> CycleFacts:
    tz = tz_of(user)
    today = local_date(now, tz)
    cycle = cycle_for(today, user.cycle_start_day)

    by_kind = spent_by_kind(db, user, cycle.start, cycle.end)
    spent_today = sum(spent_by_kind(db, user, today, today).values())
    bills = recurring.occurrences_with_status(db, user, cycle.start, cycle.end, today)
    bills_paid_today = sum(
        b.paid_amount_paise or 0
        for b in bills
        if b.status == "paid" and b.paid_at and local_date(b.paid_at, tz) == today
    )
    plan = finance.plan_for_cycle(db, user, cycle)
    income = finance.expected_income(db, user, cycle.start, cycle.end)
    contributions = finance.monthly_contributions(db, user)

    warnings: list[Warning] = []
    budget = plan.budget_paise if plan else None
    # D1: savings are separate from the spending budget; warn when they can't both fit.
    if income is not None and budget is not None and income - budget < contributions:
        warnings.append(
            Warning(
                code="savings_shortfall",
                message=(
                    "Income minus your spending budget doesn't cover your savings goals "
                    "and regular savings."
                ),
                data={
                    "income_paise": income,
                    "budget_paise": budget,
                    "savings_contributions_paise": contributions,
                    "shortfall_paise": contributions - (income - budget),
                },
            )
        )
    return CycleFacts(
        tz=tz,
        today=today,
        cycle=cycle,
        by_kind=by_kind,
        spent_paise=sum(by_kind.values()),
        spent_today_paise=spent_today,
        bills=bills,
        bills_paid_today_paise=bills_paid_today,
        plan=plan,
        income_paise=income,
        contributions_paise=contributions,
        warnings=warnings,
    )


def current_summary(db: Session, user: User, now: datetime) -> CycleSummary:
    f = facts(db, user, now)
    return CycleSummary(
        start=f.cycle.start,
        end=f.cycle.end,
        today=f.today,
        days_total=f.cycle.length_days,
        days_left=f.cycle.days_left(f.today),
        budget_paise=f.budget_paise,
        spent_paise=f.spent_paise,
        spent_today_paise=f.spent_today_paise,
        spent_by_kind=SpentByKind(**{k.value: v for k, v in f.by_kind.items()}),
        committed=CommittedSummary(
            paid_paise=f.paid_bills_paise, unpaid_paise=f.unpaid_bills_paise, items=f.bills
        ),
        income_expected_paise=f.income_paise,
        savings_contributions_paise=f.contributions_paise,
        warnings=f.warnings,
    )
