"""POST /simulate/purchase: before/after numbers for a possible one-off purchase (§4.7).

Nothing is stored. "Before" is exactly what Home and the forecast show today; "after" adds the
purchase. Both Monte Carlo runs use the same seed, so the difference is the purchase alone.
"""

from datetime import date, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.domain.cycle import cycle_for, local_date, local_range_to_utc
from app.domain.forecast.engine import predict
from app.domain.forecast.montecarlo import N_PATHS, summarise
from app.domain.ledger import safe_to_spend
from app.domain.money import format_rupees
from app.domain.simulator import (
    HORIZON_DAYS,
    TIGHT_PROBABILITY,
    CyclePlan,
    EarliestFit,
    earliest_fit,
    savings_taken,
    verdict,
)
from app.errors import Invalid
from app.models import Expense, User
from app.models.category import system_category_id
from app.schemas.simulator import (
    BeforeAfter,
    BudgetImpact,
    CategoryLimitImpact,
    EarliestFitOut,
    FoodDays,
    ProbabilityImpact,
    SafeToSpendImpact,
    SavingsImpact,
    SimulateIn,
    SimulationOut,
)
from app.services import categories, finance, recurring
from app.services.expenses import tz_of
from app.services.forecasting import CycleOutlook, outlook

FOOD_WINDOW_DAYS = 30
FOOD_MIN_DAYS = 7


def _spent(db: Session, user: User, first: date, last: date, category_id=None) -> int:
    start, end = local_range_to_utc(first, last, tz_of(user))
    stmt = select(func.coalesce(func.sum(Expense.amount_paise), 0)).where(
        Expense.user_id == user.id,
        Expense.deleted_at.is_(None),
        Expense.spent_at >= start,
        Expense.spent_at < end,
    )
    if category_id is not None:
        stmt = stmt.where(Expense.category_id == category_id)
    return int(db.scalar(stmt))


def _food_days(db: Session, user: User, today: date, price: int) -> FoodDays | None:
    """Price in "days of food": price ÷ average daily Food spending over the last 30 complete
    days (fewer if the user is newer, but at least a week)."""
    first = db.scalar(
        select(func.min(Expense.spent_at)).where(
            Expense.user_id == user.id, Expense.deleted_at.is_(None)
        )
    )
    if first is None:
        return None
    history = (today - local_date(first, tz_of(user))).days
    days = min(FOOD_WINDOW_DAYS, history)
    if days < FOOD_MIN_DAYS:
        return None
    food = _spent(
        db,
        user,
        today - timedelta(days=days),
        today - timedelta(days=1),
        system_category_id("Food"),
    )
    if food == 0:
        return None
    average = food / days
    return FoodDays(
        days=round(price / average, 1), average_daily_food_paise=round(average), based_on_days=days
    )


def _horizon(db: Session, user: User, o: CycleOutlook) -> tuple[list[CyclePlan], date]:
    """The current cycle and every following cycle that ends within 90 days."""
    f = o.facts
    horizon_end = f.today + timedelta(days=HORIZON_DAYS)
    plans = [
        CyclePlan(f.cycle.start, f.cycle.end, o.projected_total, f.budget_paise, f.income_paise)
    ]
    cycle = cycle_for(f.cycle.end + timedelta(days=1), user.cycle_start_day)
    future = []
    while cycle.end <= horizon_end:
        future.append(cycle)
        cycle = cycle_for(cycle.end + timedelta(days=1), user.cycle_start_day)
    if future:
        # The same model as today's forecast, continued day by day (index 0 = today).
        daily = predict(o.series, o.meta.model, (future[-1].end - f.today).days + 1)
        for c in future:
            bills = recurring.occurrences_with_status(db, user, c.start, c.end, f.today)
            variable = daily[(c.start - f.today).days : (c.end - f.today).days + 1].sum()
            plan = finance.plan_for_cycle(db, user, c)
            plans.append(
                CyclePlan(
                    c.start,
                    c.end,
                    sum(b.amount_paise for b in bills if b.status != "paid") + round(variable),
                    plan.budget_paise if plan else None,
                    finance.expected_income(db, user, c.start, c.end),
                )
            )
    return plans, horizon_end


def _fit_message(fit: EarliestFit, price: int) -> str:
    amount = format_rupees(price)
    if fit.status == "no_plan":
        return "Add a monthly budget or your income to see when it fits."
    rule = (
        "without cutting into your savings goals"
        if fit.basis == "savings"
        else "within your monthly budget"
    )
    if fit.status == "fits_now":
        return f"{amount} fits this cycle {rule} (estimate)."
    if fit.status == "fits_later":
        return f"Earliest it fits {rule}: {fit.date:%-d %b} (estimate)."
    if fit.status == "already_short":
        return (
            "Even without this purchase, your projected spending doesn't fit "
            + ("your savings goals" if fit.basis == "savings" else "your budget")
            + " in the next 3 months."
        )
    return f"Not within the next 3 months {rule}."


def _headline(v: str, budget: BudgetImpact | None, prob: ProbabilityImpact | None) -> str:
    if v == "no_budget" or budget is None:
        return "Set a monthly budget to see how this fits."
    if v == "over_budget":
        return (
            f"This would take you about {format_rupees(budget.over_budget_by.after)} over budget "
            "this cycle (estimate)."
        )
    spare = format_rupees(budget.budget_paise - budget.projected_total.after)
    if v == "tight":
        if prob is not None and prob.overrun_probability_after >= TIGHT_PROBABILITY:
            after = round(prob.overrun_probability_after * 100)
            before = round(prob.overrun_probability_before * 100)
            return (
                f"Fits, but tight: about a {after}% chance of going over budget "
                f"({before}% without it)."
            )
        return "Fits your budget, but it eats into this cycle's savings."
    return f"Fits: you'd still finish about {spare} under budget (estimate)."


def simulate(db: Session, user: User, body: SimulateIn, now: datetime) -> SimulationOut:
    o = outlook(db, user, now)
    f = o.facts
    price = body.price_paise
    planned = body.planned_date or f.today
    if not f.today <= planned <= f.cycle.end:
        raise Invalid(
            f"Pick a day between today and the end of this cycle ({f.cycle.end:%-d %b}).",
            code="planned_date_out_of_cycle",
        )
    category = categories.get_usable(db, user, body.category_id) if body.category_id else None
    budget = f.budget_paise

    sts = None
    if budget is not None:
        common = dict(
            budget_paise=budget,
            spent_before_today_paise=f.spent_before_today_paise,
            bills_paid_today_paise=f.bills_paid_today_paise,
            days_left=o.days_left,
        )
        before = safe_to_spend(
            unpaid_bills_paise=f.unpaid_bills_paise, spent_today_paise=f.spent_today_paise, **common
        )
        after = safe_to_spend(  # today: spent now; later this cycle: set aside like a bill
            unpaid_bills_paise=f.unpaid_bills_paise + (price if planned > f.today else 0),
            spent_today_paise=f.spent_today_paise + (price if planned == f.today else 0),
            **common,
        )
        available = budget - f.spent_before_today_paise - before.bills_reserved_paise
        sts = SafeToSpendImpact(
            daily_allowance=BeforeAfter(
                before=before.daily_allowance_paise,
                after=max(0, available - price) // o.days_left,
            ),
            left_today=BeforeAfter(before=before.left_today_paise, after=after.left_today_paise),
            days_left=o.days_left,
        )

    projected = o.projected_total
    budget_out = None
    if budget is not None:
        over_before = max(0, projected - budget)
        over_after = max(0, projected + price - budget)
        budget_out = BudgetImpact(
            budget_paise=budget,
            projected_total=BeforeAfter(before=projected, after=projected + price),
            over_budget_by=BeforeAfter(before=over_before, after=over_after),
            overspend_caused_paise=over_after - over_before,
        )

    savings_out = None
    if f.income_paise is not None:
        savings_out = SavingsImpact(
            income_paise=f.income_paise,
            contributions_paise=f.contributions_paise,
            taken_from_savings=BeforeAfter(
                before=savings_taken(f.income_paise, f.contributions_paise, projected) or 0,
                after=savings_taken(f.income_paise, f.contributions_paise, projected + price) or 0,
            ),
        )

    prob = None
    if "overrun_probability" in o.meta.allowed_badges:
        r_before = summarise(o.simulate(), budget)
        r_after = summarise(o.simulate(extra=[(planned, price)]), budget)
        prob = ProbabilityImpact(
            overrun_probability_before=r_before.overrun_probability,
            overrun_probability_after=r_after.overrun_probability,
            runway_early_before=r_before.runway[0],
            runway_early_after=r_after.runway[0],
            simulations=N_PATHS,
        )

    limit_out = None
    if category is not None and f.plan is not None:
        limit = next(
            (cl.limit_paise for cl in f.plan.category_limits if cl.category_id == category.id),
            None,
        )
        if limit is not None:
            spent = _spent(db, user, f.cycle.start, f.today, category.id)
            limit_out = CategoryLimitImpact(
                category_id=category.id,
                name=category.name,
                limit_paise=limit,
                spent=BeforeAfter(before=spent, after=spent + price),
                over_limit_by_after_paise=max(0, spent + price - limit),
            )

    plans, horizon_end = _horizon(db, user, o)
    fit = earliest_fit(plans, f.today, price, f.contributions_paise)
    v = verdict(
        budget=budget,
        projected_after=projected + price,
        overrun_after=prob.overrun_probability_after if prob else None,
        savings_taken_after=savings_out.taken_from_savings.after if savings_out else None,
    )
    return SimulationOut(
        price_paise=price,
        planned_date=planned,
        category_id=category.id if category else None,
        today=f.today,
        cycle_start=f.cycle.start,
        cycle_end=f.cycle.end,
        meta=o.meta,
        verdict=v,
        headline=_headline(v, budget_out, prob),
        safe_to_spend=sts,
        budget=budget_out,
        savings=savings_out,
        probability=prob,
        category_limit=limit_out,
        food_days=_food_days(db, user, f.today, price),
        earliest_fit=EarliestFitOut(
            status=fit.status,
            date=fit.date,
            basis=fit.basis,
            horizon_end=horizon_end,
            message=_fit_message(fit, price),
        ),
    )
