"""Deterministic synthetic spending generator. Pure: no database, no wall clock.

Same (profile, start, now, timezone, seed) → byte-identical dataset. All randomness flows from
one `random.Random(seed)` consumed in a fixed order.

Model, per local day:
  1. With probability `zero_spend_*` the day has no variable spending (bills may still be paid).
  2. Otherwise each template draws a Poisson number of purchases with rate
        rate × (weekday|weekend factor) × (1 + (day_multiplier − 1) × payday_sensitivity)
        × festive boost,
     where day_multiplier = payday bump (fading over ~4 days) × month-end squeeze.
  3. Amount ~ lognormal(median, sigma) clamped to [min, max], or one of `fixed_prices`.
  4. Time of day from the template's hour windows.
Separately: bills are paid on/just after their due date, and each month may get one big
one-off purchase shortly after payday.
"""

import calendar
import math
import random
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from app.domain.cycle import add_months, clamped_date
from app.domain.enums import ExpenseKind
from app.domain.synthetic.profiles import DIWALI, PROFILES, Profile, SpendTemplate

FESTIVE_BOOST = 1.8
FESTIVE_WINDOW_DAYS = 12


@dataclass(frozen=True)
class GenExpense:
    spent_at: datetime  # timezone-aware UTC
    amount_paise: int
    category: str
    merchant: str
    kind: ExpenseKind
    tags: tuple[str, ...] = ()
    note: str | None = None
    bill_key: str | None = None  # set for bill payments
    occurrence_date: date | None = None


@dataclass(frozen=True)
class GenBill:
    key: str
    name: str
    category: str
    amount_paise: int
    due_day: int
    merchant: str


@dataclass(frozen=True)
class GenGoal:
    name: str
    target_paise: int
    monthly_contribution_paise: int
    saved_paise: int


@dataclass(frozen=True)
class SyntheticDataset:
    profile: str
    seed: int
    start: date
    end: date  # local "today"
    payday_rule: str
    income_name: str
    income_paise: int
    income_pay_day: int  # 1 or 31 (31 clamps to month end ≈ last working day)
    bills: tuple[GenBill, ...]
    expenses: tuple[GenExpense, ...]  # sorted by spent_at
    budget_paise: int
    category_limits_paise: dict[str, int]
    goals: tuple[GenGoal, ...]


# ---------- small deterministic helpers ----------


def _poisson(rng: random.Random, lam: float) -> int:
    if lam <= 0:
        return 0
    threshold, k, p = math.exp(-lam), 0, 1.0
    while True:
        p *= rng.random()
        if p <= threshold:
            return k
        k += 1


def _weighted(rng: random.Random, options):
    names = [o[0] for o in options]
    weights = [o[-1] for o in options]
    return rng.choices(names, weights=weights, k=1)[0]


def _round(rupees: float, mode: str) -> int:
    if mode == "ten":
        return max(10, int(round(rupees / 10)) * 10)
    if mode == "retail":  # ₹1,099 / ₹549 style price points
        return max(49, int(math.ceil(rupees / 50)) * 50 - 1)
    return max(1, int(round(rupees)))


def _amount(rng: random.Random, t: SpendTemplate) -> int:
    if t.fixed_prices:
        return rng.choice(t.fixed_prices) * 100
    raw = rng.lognormvariate(math.log(t.median_rupees), t.sigma)
    rupees = min(max(raw, t.min_rupees), t.max_rupees)
    return _round(rupees, t.rounding) * 100


def _time_of_day(rng: random.Random, hours) -> time:
    start, end, _ = hours[rng.choices(range(len(hours)), weights=[h[2] for h in hours])[0]]
    minute_of_window = rng.randrange((end - start) * 60)
    return time(start + minute_of_window // 60, minute_of_window % 60)


def _payday_in(rule: str, year: int, month: int) -> date:
    if rule == "first":
        return date(year, month, 1)
    d = date(year, month, calendar.monthrange(year, month)[1])  # last working day (Mon–Fri)
    while d.weekday() >= 5:
        d -= timedelta(days=1)
    return d


def _paydays(rule: str, first: date, last: date) -> list[date]:
    """Paydays from the month before `first` to the month after `last`, so every day in range
    has both a previous and a next payday."""
    y, m = add_months(first.year, first.month, -1)
    end = add_months(last.year, last.month, 1)
    out = []
    while (y, m) <= end:
        out.append(_payday_in(rule, y, m))
        y, m = add_months(y, m, 1)
    return out


def _day_multiplier(profile: Profile, day: date, paydays: list[date]) -> float:
    previous = max(p for p in paydays if p <= day)
    upcoming = min(p for p in paydays if p > day)
    since = (day - previous).days
    bump = 1 + profile.payday_bump * math.exp(-since / 1.5) if since <= 4 else 1.0
    squeeze = profile.month_end_squeeze if (upcoming - day).days <= 5 else 1.0
    return bump * squeeze


def _is_festive(day: date) -> bool:
    md = DIWALI.get(day.year)
    if md is None:
        return False
    diwali = date(day.year, *md)
    return diwali - timedelta(days=FESTIVE_WINDOW_DAYS) <= day <= diwali


def _local(day: date, at: time, tz: ZoneInfo) -> datetime:
    return datetime.combine(day, at, tzinfo=tz)


# ---------- main entry point ----------


def generate(
    profile_key: str, start: date, now: datetime, tz: ZoneInfo, seed: int
) -> SyntheticDataset:
    if profile_key not in PROFILES:
        raise ValueError(f"unknown profile '{profile_key}'")
    if now.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    profile = PROFILES[profile_key]
    rng = random.Random(f"{profile_key}:{seed}")  # string seeds are stable across runs
    today = now.astimezone(tz).date()
    if start > today:
        raise ValueError("start must not be after today")

    payday_rule = rng.choice(profile.payday_rules)
    paydays = _paydays(payday_rule, start, today)
    expenses: list[GenExpense] = []

    def add(day: date, at: time, **fields) -> None:
        local = _local(day, at, tz)
        if local <= now:  # never generate the future (including later today)
            expenses.append(GenExpense(spent_at=local.astimezone(now.tzinfo), **fields))

    # 1. everyday variable spending
    day = start
    while day <= today:
        weekend = day.weekday() >= 5
        zero_p = profile.zero_spend_weekend if weekend else profile.zero_spend_weekday
        is_zero_day = rng.random() < zero_p
        multiplier = _day_multiplier(profile, day, paydays)
        festive = _is_festive(day)
        for t in profile.templates:
            factor = t.weekend_factor if weekend else t.weekday_factor
            lam = t.rate * factor * (1 + (multiplier - 1) * t.payday_sensitivity)
            if t.festive and festive:
                lam *= FESTIVE_BOOST
            count = _poisson(rng, lam)
            for _ in range(count):
                amount = _amount(rng, t)
                merchant = _weighted(rng, t.merchants)
                at = _time_of_day(rng, t.hours)
                if not is_zero_day:  # draws still consumed → stable stream either way
                    add(
                        day,
                        at,
                        amount_paise=amount,
                        category=t.category,
                        merchant=merchant,
                        kind=ExpenseKind.VARIABLE,
                        tags=t.tags,
                    )
        day += timedelta(days=1)

    # 2. one big one-off purchase in some months, a few days after payday
    for payday in paydays:
        if rng.random() < profile.one_off_monthly_probability:
            template = rng.choice(profile.one_offs)
            when = payday + timedelta(days=rng.randrange(0, 8))
            rupees = rng.uniform(template.min_rupees, template.max_rupees)
            merchant = rng.choice(template.merchants)
            at = _time_of_day(rng, ((11, 23, 1.0),))
            if start <= when <= today:
                add(
                    when,
                    at,
                    amount_paise=_round(rupees, "retail") * 100,
                    category=template.category,
                    merchant=merchant,
                    kind=ExpenseKind.ONE_OFF,
                    note=template.note,
                )

    # 3. bills: paid on the due date or 1–2 days late; a "sometimes late" bill due in the last
    #    week is left unpaid so the demo shows an overdue bill.
    bills = tuple(
        GenBill(b.key, b.name, b.category, b.amount_rupees * 100, b.due_day, b.merchant)
        for b in profile.bills
    )
    for template in profile.bills:
        y, m = start.year, start.month
        while (y, m) <= (today.year, today.month):
            due = clamped_date(y, m, template.due_day)
            y, m = add_months(y, m, 1)
            delay = rng.choices((0, 1, 2), weights=(0.7, 0.2, 0.1))[0]
            at = _time_of_day(rng, ((9, 22, 1.0),))
            if due < start or due > today:
                continue
            if template.sometimes_late and (today - due).days < 7:
                continue  # left overdue on purpose
            paid_on = min(due + timedelta(days=delay), today)
            add(
                paid_on,
                at,
                amount_paise=template.amount_rupees * 100,
                category=template.category,
                merchant=template.merchant,
                kind=ExpenseKind.COMMITTED,
                bill_key=template.key,
                occurrence_date=due,
            )

    expenses.sort(key=lambda e: (e.spent_at, e.merchant, e.amount_paise))

    paid_cycles = sum(1 for p in paydays if start <= p <= today) or 1
    goals = tuple(
        GenGoal(
            name, target * 100, contribution * 100, min(target, contribution * paid_cycles) * 100
        )
        for name, target, contribution in profile.goals
    )
    return SyntheticDataset(
        profile=profile.key,
        seed=seed,
        start=start,
        end=today,
        payday_rule=payday_rule,
        income_name=profile.income_name,
        income_paise=profile.income_rupees * 100,
        income_pay_day=1 if payday_rule == "first" else 31,
        bills=bills,
        expenses=tuple(expenses),
        budget_paise=profile.budget_rupees * 100,
        category_limits_paise={k: v * 100 for k, v in profile.category_limits_rupees.items()},
        goals=goals,
    )
