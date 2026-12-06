"""Load and wipe clearly-labelled synthetic demo data for one user."""

from dataclasses import asdict, dataclass
from datetime import datetime

from sqlalchemy import delete, exists, select, update
from sqlalchemy.orm import Session

from app.domain.cycle import cycle_for, local_date, previous_cycle
from app.domain.enums import ExpenseSource, Frequency
from app.domain.synthetic.generator import generate
from app.errors import Conflict
from app.models import (
    BacktestRun,
    BudgetPlan,
    CategoryBudget,
    Expense,
    IncomeSource,
    InsightDismissal,
    RecurringExpense,
    SavingsGoal,
    Tag,
    User,
    expense_tags,
)
from app.models.category import system_category_id
from app.services.expenses import resolve_tags, tz_of

SYNTHETIC_TABLES = (Expense, RecurringExpense, IncomeSource, SavingsGoal, BudgetPlan)


@dataclass
class SeedResult:
    profile: str
    seed: int
    start: str
    end: str
    payday_rule: str
    expenses: int
    bills: int
    income_sources: int
    savings_goals: int


@dataclass
class WipeResult:
    expenses: int
    bills: int
    income_sources: int
    savings_goals: int
    budget_plans: int


def has_synthetic_data(db: Session, user: User) -> bool:
    return any(
        db.scalar(select(exists().where(m.user_id == user.id, m.is_synthetic.is_(True))))
        for m in SYNTHETIC_TABLES
    )


def _has_real_data(db: Session, user: User) -> bool:
    return any(
        db.scalar(select(exists().where(m.user_id == user.id, m.is_synthetic.is_(False))))
        for m in SYNTHETIC_TABLES
    )


def wipe(db: Session, user: User, *, commit: bool = True) -> WipeResult:
    """Hard-deletes every synthetic row of this user. Real rows are never touched; a real
    expense that paid a synthetic bill is kept and simply unlinked from it."""
    synthetic_bills = select(RecurringExpense.id).where(
        RecurringExpense.user_id == user.id, RecurringExpense.is_synthetic.is_(True)
    )
    db.execute(
        update(Expense)
        .where(Expense.is_synthetic.is_(False), Expense.recurring_expense_id.in_(synthetic_bills))
        .values(recurring_expense_id=None, occurrence_date=None)
    )
    counts = {}
    for name, model in (
        ("expenses", Expense),
        ("bills", RecurringExpense),
        ("income_sources", IncomeSource),
        ("savings_goals", SavingsGoal),
        ("budget_plans", BudgetPlan),
    ):
        result = db.execute(
            delete(model).where(model.user_id == user.id, model.is_synthetic.is_(True))
        )
        counts[name] = result.rowcount
    # Cached backtests were trained on the demo history; the next request recomputes them.
    db.execute(delete(BacktestRun).where(BacktestRun.user_id == user.id))
    # Dismissed insights pointed at demo expenses; start fresh.
    db.execute(delete(InsightDismissal).where(InsightDismissal.user_id == user.id))
    # Tags that no remaining expense uses (e.g. created only by the generator).
    db.execute(
        delete(Tag).where(
            Tag.user_id == user.id,
            ~exists().where(expense_tags.c.tag_id == Tag.id),
        )
    )
    if commit:
        db.commit()
    return WipeResult(**counts)


def scale_limits(limits: dict[str, int], old_budget: int, new_budget: int) -> dict[str, int]:
    """Resize a profile's category limits to the budget the user chose, keeping each one's
    share of the budget. Whole rupees, and never below ₹1 (a limit must be positive)."""
    return {
        name: max(100, round(limit * new_budget / old_budget / 100) * 100)
        for name, limit in limits.items()
    }


def seed(
    db: Session,
    user: User,
    profile: str,
    months: int,
    seed_value: int,
    now: datetime,
    budget_paise: int | None = None,
):
    """`budget_paise`, when given, replaces the profile's own monthly budget, and the
    profile's category limits are resized to fit it."""
    if _has_real_data(db, user):
        raise Conflict(
            "Demo data can only be loaded into an account without real data. "
            "Create a separate demo account.",
            code="account_has_real_data",
        )
    wipe(db, user, commit=False)  # re-seeding replaces earlier demo data

    tz = tz_of(user)
    cycle = cycle_for(local_date(now, tz), user.cycle_start_day)
    for _ in range(months):
        cycle = previous_cycle(cycle, user.cycle_start_day)
    data = generate(profile, cycle.start, now, tz, seed_value)

    db.add(
        IncomeSource(
            user_id=user.id,
            name=data.income_name,
            amount_paise=data.income_paise,
            frequency=Frequency.MONTHLY,
            pay_day=data.income_pay_day,
            is_synthetic=True,
        )
    )
    limits = data.category_limits_paise
    if budget_paise is not None:
        limits = scale_limits(limits, data.budget_paise, budget_paise)
    plan = BudgetPlan(
        user_id=user.id,
        effective_from=data.start,
        budget_paise=data.budget_paise if budget_paise is None else budget_paise,
        is_synthetic=True,
        category_limits=[
            CategoryBudget(category_id=system_category_id(name), limit_paise=limit)
            for name, limit in limits.items()
        ],
    )
    db.add(plan)
    for g in data.goals:
        db.add(SavingsGoal(user_id=user.id, is_synthetic=True, **asdict(g)))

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
            is_synthetic=True,
        )
        db.add(rule)
        db.flush()
        bill_ids[b.key] = rule.id

    tag_names = sorted({t for e in data.expenses for t in e.tags})
    tags = {t.name: t for t in resolve_tags(db, user, tag_names)}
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
                source=ExpenseSource.SYNTHETIC,
                recurring_expense_id=bill_ids[e.bill_key] if e.bill_key else None,
                occurrence_date=e.occurrence_date,
                tags=[tags[t] for t in e.tags],
                is_synthetic=True,
            )
        )
    db.commit()
    return SeedResult(
        profile=data.profile,
        seed=data.seed,
        start=data.start.isoformat(),
        end=data.end.isoformat(),
        payday_rule=data.payday_rule,
        expenses=len(data.expenses),
        bills=len(data.bills),
        income_sources=1,
        savings_goals=len(data.goals),
    )
