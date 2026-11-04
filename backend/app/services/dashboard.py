import uuid
from datetime import date, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.domain.cycle import local_range_to_utc
from app.domain.enums import ExpenseKind
from app.domain.ledger import runway, safe_to_spend
from app.models import BudgetPlan, Category, Expense, User
from app.schemas.common import Warning
from app.schemas.dashboard import (
    BillsOut,
    CategorySpend,
    CycleInfo,
    GoalProgress,
    HomeSummary,
    RunwayOut,
    SafeToSpendOut,
    SavingsOut,
)
from app.services import cycles, demo, finance
from app.services import expenses as expense_service
from app.services.expenses import ExpenseFilters, to_out, tz_of

RECENT_COUNT = 5


def category_spend(
    db: Session, user: User, first: date, last: date, plan: BudgetPlan | None
) -> list[CategorySpend]:
    """Spend per category over local days [first, last], merged with the plan's limits.
    Categories with a limit but no spending are included (at ₹0)."""
    start, end = local_range_to_utc(first, last, tz_of(user))
    rows = db.execute(
        select(Expense.category_id, func.sum(Expense.amount_paise), func.count())
        .where(
            Expense.user_id == user.id,
            Expense.deleted_at.is_(None),
            Expense.spent_at >= start,
            Expense.spent_at < end,
        )
        .group_by(Expense.category_id)
    ).all()
    spent = {cid: (int(total), int(count)) for cid, total, count in rows}
    limits: dict[uuid.UUID, int] = (
        {cl.category_id: cl.limit_paise for cl in plan.category_limits} if plan else {}
    )
    ids = set(spent) | set(limits)
    if not ids:
        return []
    categories = {c.id: c for c in db.scalars(select(Category).where(Category.id.in_(ids)))}
    total = sum(t for t, _ in spent.values())
    out = []
    for cid in ids:
        amount, count = spent.get(cid, (0, 0))
        limit = limits.get(cid)
        c = categories[cid]
        out.append(
            CategorySpend(
                category_id=cid,
                name=c.name,
                icon=c.icon,
                color=c.color,
                spent_paise=amount,
                count=count,
                limit_paise=limit,
                percent_of_limit=round(amount / limit * 100, 1) if limit else None,
                share_of_spent=round(amount / total, 4) if total else 0.0,
                over_limit=limit is not None and amount > limit,
            )
        )
    out.sort(key=lambda c: (-c.spent_paise, c.name))
    return out


def home(db: Session, user: User, now: datetime) -> HomeSummary:
    f = cycles.facts(db, user, now)
    days_left = f.cycle.days_left(f.today)
    budget = f.budget_paise

    # Average daily *variable* spending over complete days of this cycle (bills and one-offs
    # are excluded: they aren't "daily" spending). None on the first day of the cycle.
    average = None
    if f.days_elapsed > 0:
        before = cycles.spent_by_kind(db, user, f.cycle.start, f.today - timedelta(days=1))
        average = before.get(ExpenseKind.VARIABLE, 0) // f.days_elapsed

    sts = None
    runway_out = None
    warnings = list(f.warnings)
    if budget is not None:
        s = safe_to_spend(
            budget_paise=budget,
            spent_before_today_paise=f.spent_before_today_paise,
            unpaid_bills_paise=f.unpaid_bills_paise,
            bills_paid_today_paise=f.bills_paid_today_paise,
            spent_today_paise=f.spent_today_paise,
            days_left=days_left,
        )
        sts = SafeToSpendOut(**{k: getattr(s, k) for k in SafeToSpendOut.model_fields})
        if s.is_deficit:
            warnings.append(
                Warning(
                    code="budget_deficit",
                    message="Spending plus unpaid bills already exceed this cycle's budget.",
                    data={"deficit_paise": s.deficit_paise},
                )
            )
        if average is not None:
            r = runway(
                budget_paise=budget,
                spent_so_far_paise=f.spent_paise,
                average_daily_variable_paise=average,
                unpaid_bills=[(b.due_date, b.amount_paise) for b in f.bills if b.status != "paid"],
                today=f.today,
                cycle_end=f.cycle.end,
            )
            runway_out = RunwayOut(
                average_daily_variable_paise=average,
                projected_total_paise=r.projected_total_paise,
                runs_out_on=r.runs_out_on,
                spare_paise=r.spare_paise,
                over_by_paise=r.over_by_paise,
            )

    breakdown = category_spend(db, user, f.cycle.start, f.today, f.plan)
    for c in breakdown:
        if c.over_limit:
            warnings.append(
                Warning(
                    code="category_over_limit",
                    message=f"{c.name} is over its limit for this cycle.",
                    data={
                        "category_id": str(c.category_id),
                        "spent_paise": c.spent_paise,
                        "limit_paise": c.limit_paise,
                    },
                )
            )

    recent, _ = expense_service.list_page(db, user, ExpenseFilters(), RECENT_COUNT, None)
    goals = [g for g in finance.list_goals(db, user) if g.is_active]

    return HomeSummary(
        cycle=CycleInfo(
            start=f.cycle.start,
            end=f.cycle.end,
            today=f.today,
            days_total=f.cycle.length_days,
            days_left=days_left,
            days_elapsed=f.days_elapsed,
        ),
        budget_paise=budget,
        spent_paise=f.spent_paise,
        remaining_paise=budget - f.spent_paise if budget is not None else None,
        spent_today_paise=f.spent_today_paise,
        safe_to_spend=sts,
        average_daily_spend_paise=average,
        runway=runway_out,
        bills=BillsOut(
            overdue=[b for b in f.bills if b.status == "overdue"],
            upcoming=[b for b in f.bills if b.status == "unpaid"],
            unpaid_total_paise=f.unpaid_bills_paise,
        ),
        recent_transactions=[to_out(e, f.tz) for e in recent],
        category_breakdown=breakdown,
        savings=SavingsOut(
            goals=[
                GoalProgress(
                    id=g.id,
                    name=g.name,
                    target_paise=g.target_paise,
                    saved_paise=g.saved_paise,
                    monthly_contribution_paise=g.monthly_contribution_paise,
                    progress=round(min(1.0, g.saved_paise / g.target_paise), 4),
                    target_date=g.target_date,
                    is_synthetic=g.is_synthetic,
                )
                for g in goals
            ],
            monthly_contributions_paise=f.contributions_paise,
        ),
        income_expected_paise=f.income_paise,
        has_synthetic_data=demo.has_synthetic_data(db, user),
        warnings=warnings,
    )
