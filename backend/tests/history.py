"""Months of realistic history for one test account, written straight into its database.

The app has no demo data any more (D32); tests of forecasting, insights, analytics and the
simulator still need a long, varied history, so they load the synthetic generator's output here.
"""

import uuid
from dataclasses import asdict

from app.domain.cycle import cycle_for, local_date, previous_cycle
from app.domain.enums import ExpenseSource, Frequency
from app.domain.synthetic.generator import generate
from app.models import (
    BudgetPlan,
    CategoryBudget,
    Expense,
    IncomeSource,
    RecurringExpense,
    SavingsGoal,
    User,
)
from app.models.category import system_category_id
from app.services.expenses import resolve_tags, tz_of


def scale_limits(limits: dict[str, int], old_budget: int, new_budget: int) -> dict[str, int]:
    return {
        name: max(100, round(limit * new_budget / old_budget / 100) * 100)
        for name, limit in limits.items()
    }


def load_history(
    api,
    profile: str = "young_professional",
    months: int = 3,
    seed: int = 7,
    budget_paise: int | None = None,
) -> dict:
    """Income, a budget plan, goals, bills and their payments, and every day's spending for
    `months` full cycles before today, for the account `api` is signed in as."""
    app = api.client.app
    now = app.state.clock.now()
    with app.state.session_factory() as db:
        user = db.get(User, uuid.UUID(api.user["id"]))
        tz = tz_of(user)
        cycle = cycle_for(local_date(now, tz), user.cycle_start_day)
        for _ in range(months):
            cycle = previous_cycle(cycle, user.cycle_start_day)
        data = generate(profile, cycle.start, now, tz, seed)

        db.add(
            IncomeSource(
                user_id=user.id,
                name=data.income_name,
                amount_paise=data.income_paise,
                frequency=Frequency.MONTHLY,
                pay_day=data.income_pay_day,
            )
        )
        limits = data.category_limits_paise
        if budget_paise is not None:
            limits = scale_limits(limits, data.budget_paise, budget_paise)
        db.add(
            BudgetPlan(
                user_id=user.id,
                effective_from=data.start,
                budget_paise=data.budget_paise if budget_paise is None else budget_paise,
                category_limits=[
                    CategoryBudget(category_id=system_category_id(name), limit_paise=limit)
                    for name, limit in limits.items()
                ],
            )
        )
        for g in data.goals:
            db.add(SavingsGoal(user_id=user.id, **asdict(g)))

        bill_ids = {}
        for b in data.bills:
            rule = RecurringExpense(
                user_id=user.id,
                name=b.name,
                amount_paise=b.amount_paise,
                category_id=system_category_id(b.category),
                merchant=b.merchant,
                frequency=Frequency.MONTHLY,
                due_day=b.due_day,
                start_date=data.start,
            )
            db.add(rule)
            db.flush()
            bill_ids[b.key] = rule.id

        tags = {
            t.name: t
            for t in resolve_tags(db, user, sorted({t for e in data.expenses for t in e.tags}))
        }
        for e in data.expenses:
            db.add(
                Expense(
                    user_id=user.id,
                    amount_paise=e.amount_paise,
                    spent_at=e.spent_at,
                    time_known=True,
                    category_id=system_category_id(e.category),
                    merchant=e.merchant,
                    note=e.note,
                    kind=e.kind,
                    source=ExpenseSource.MANUAL,
                    recurring_expense_id=bill_ids[e.bill_key] if e.bill_key else None,
                    occurrence_date=e.occurrence_date,
                    tags=[tags[t] for t in e.tags],
                )
            )
        db.commit()
    return {
        "start": data.start.isoformat(),
        "end": data.end.isoformat(),
        "expenses": len(data.expenses),
        "bills": len(data.bills),
    }
