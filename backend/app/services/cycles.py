from datetime import date, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.domain.cycle import cycle_for, local_date, local_range_to_utc
from app.domain.enums import ExpenseKind
from app.models import Expense, User
from app.schemas.common import Warning
from app.schemas.finance import CommittedSummary, CycleSummary, SpentByKind
from app.services import finance, recurring
from app.services.expenses import tz_of


def _spent(db: Session, user: User, first: date, last: date) -> dict[ExpenseKind, int]:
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


def current_summary(db: Session, user: User, now: datetime) -> CycleSummary:
    today = local_date(now, tz_of(user))
    cycle = cycle_for(today, user.cycle_start_day)

    by_kind = _spent(db, user, cycle.start, cycle.end)
    spent_today = sum(_spent(db, user, today, today).values())

    items = recurring.occurrences_with_status(db, user, cycle.start, cycle.end, today)
    paid = sum(o.paid_amount_paise or 0 for o in items if o.status == "paid")
    unpaid = sum(o.amount_paise for o in items if o.status != "paid")

    plan = finance.plan_for_cycle(db, user, cycle)
    budget = plan.budget_paise if plan else None
    income = finance.expected_income(db, user, cycle.start, cycle.end)
    contributions = finance.monthly_contributions(db, user)

    warnings: list[Warning] = []
    # D1: savings are separate from the spending budget; warn when they can't both fit.
    if income is not None and budget is not None and income - budget < contributions:
        warnings.append(
            Warning(
                code="savings_shortfall",
                message="Income minus your spending budget doesn't cover your savings goals.",
                data={
                    "income_paise": income,
                    "budget_paise": budget,
                    "savings_contributions_paise": contributions,
                    "shortfall_paise": contributions - (income - budget),
                },
            )
        )

    return CycleSummary(
        start=cycle.start,
        end=cycle.end,
        today=today,
        days_total=cycle.length_days,
        days_left=cycle.days_left(today),
        budget_paise=budget,
        spent_paise=sum(by_kind.values()),
        spent_today_paise=spent_today,
        spent_by_kind=SpentByKind(**{k.value: v for k, v in by_kind.items()}),
        committed=CommittedSummary(paid_paise=paid, unpaid_paise=unpaid, items=items),
        income_expected_paise=income,
        savings_contributions_paise=contributions,
        warnings=warnings,
    )
