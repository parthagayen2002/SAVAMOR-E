import statistics
from collections import defaultdict
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from app.domain.enums import ExpenseKind
from app.domain.synthetic.generator import generate
from app.domain.synthetic.profiles import PROFILES

IST = ZoneInfo("Asia/Kolkata")
NOW = datetime(2026, 11, 4, 6, 30, tzinfo=UTC)  # 12:00 IST
START = date(2026, 7, 1)
PROFILE_KEYS = sorted(PROFILES)


def local_day(e):
    return e.spent_at.astimezone(IST).date()


@pytest.mark.parametrize("profile", PROFILE_KEYS)
def test_same_seed_same_data_different_seed_different_data(profile):
    a = generate(profile, START, NOW, IST, seed=7)
    b = generate(profile, START, NOW, IST, seed=7)
    c = generate(profile, START, NOW, IST, seed=8)
    assert a == b
    assert a.expenses != c.expenses


@pytest.mark.parametrize("profile", PROFILE_KEYS)
def test_basic_invariants(profile):
    ds = generate(profile, START, NOW, IST, seed=1)
    assert ds.expenses
    assert all(e.spent_at <= NOW for e in ds.expenses), "nothing in the future"
    assert all(START <= local_day(e) <= date(2026, 11, 4) for e in ds.expenses)
    assert all(e.amount_paise > 0 and e.amount_paise % 100 == 0 for e in ds.expenses)
    assert list(ds.expenses) == sorted(
        ds.expenses, key=lambda e: (e.spent_at, e.merchant, e.amount_paise)
    )
    categories = {
        "Food",
        "Transport",
        "Shopping",
        "Entertainment",
        "Education",
        "Bills & subscriptions",
        "Healthcare",
        "Travel",
        "Other",
    }
    assert {e.category for e in ds.expenses} <= categories


@pytest.mark.parametrize("profile", PROFILE_KEYS)
def test_bills_paid_at_most_once_per_due_date_never_before_due(profile):
    ds = generate(profile, START, NOW, IST, seed=3)
    payments = [e for e in ds.expenses if e.bill_key]
    keys = [(e.bill_key, e.occurrence_date) for e in payments]
    assert len(keys) == len(set(keys))
    assert all(e.kind == ExpenseKind.COMMITTED for e in payments)
    assert all(0 <= (local_day(e) - e.occurrence_date).days <= 2 for e in payments)
    # every variable/one-off row is NOT linked to a bill
    assert all(e.bill_key is None for e in ds.expenses if e.kind != ExpenseKind.COMMITTED)


def test_recent_late_bill_left_overdue_for_demo():
    ds = generate("young_professional", START, NOW, IST, seed=3)
    electricity = [e.occurrence_date for e in ds.expenses if e.bill_key == "electricity"]
    assert date(2026, 10, 12) in electricity  # older months are paid
    rent = [e.occurrence_date for e in ds.expenses if e.bill_key == "rent"]
    assert date(2026, 11, 5) not in rent  # not due yet


def _daily_variable(profile, seeds=range(15), start=date(2026, 3, 1)):
    days = defaultdict(int)
    for s in seeds:
        for e in generate(profile, start, NOW, IST, seed=s).expenses:
            if e.kind == ExpenseKind.VARIABLE:
                days[(s, local_day(e))] += e.amount_paise
    return days, len(seeds), start


def test_weekends_cost_more_for_young_professional():
    days, n_seeds, start = _daily_variable("young_professional")
    all_days = [start + timedelta(d) for d in range((date(2026, 11, 3) - start).days + 1)]
    weekday = [days.get((s, d), 0) for s in range(n_seeds) for d in all_days if d.weekday() < 5]
    weekend = [days.get((s, d), 0) for s in range(n_seeds) for d in all_days if d.weekday() >= 5]
    assert statistics.mean(weekend) > 1.15 * statistics.mean(weekday)


@pytest.mark.parametrize("profile", PROFILE_KEYS)
def test_payday_bump_and_month_end_squeeze(profile):
    days, n_seeds, start = _daily_variable(profile)
    # Use only profiles' "first" payday rule seeds for a clean comparison
    first_rule_seeds = [
        s
        for s in range(n_seeds)
        if generate(profile, start, NOW, IST, seed=s).payday_rule == "first"
    ]
    after_payday, mid_month, month_end = [], [], []
    for s in first_rule_seeds:
        d = start
        while d <= date(2026, 10, 31):
            amount = days.get((s, d), 0)
            if d.day <= 2:
                after_payday.append(amount)
            elif 10 <= d.day <= 20:
                mid_month.append(amount)
            elif d.day >= 27:
                month_end.append(amount)
            d += timedelta(days=1)
    assert statistics.mean(after_payday) > 1.15 * statistics.mean(mid_month)
    assert statistics.mean(month_end) < statistics.mean(mid_month)


@pytest.mark.parametrize("profile", PROFILE_KEYS)
def test_zero_spend_days_and_one_offs_occur(profile):
    days, n_seeds, start = _daily_variable(profile)
    total_days = n_seeds * ((date(2026, 11, 3) - start).days + 1)
    zero_share = 1 - len(days) / total_days
    assert 0.03 < zero_share < 0.35
    one_offs = [
        e
        for s in range(10)
        for e in generate(profile, start, NOW, IST, seed=s).expenses
        if e.kind == ExpenseKind.ONE_OFF
    ]
    assert one_offs and all(e.note for e in one_offs)


def test_indian_merchants_and_tags():
    ds = generate("young_professional", START, NOW, IST, seed=5)
    merchants = {e.merchant for e in ds.expenses}
    assert {"Swiggy", "Zomato", "Namma Metro"} <= merchants
    assert merchants & {"Uber", "Ola", "Rapido"}
    assert merchants & {"Amazon", "Flipkart", "Myntra"}
    assert any("delivery" in e.tags for e in ds.expenses if e.merchant in ("Swiggy", "Zomato"))
    student = generate("student", START, NOW, IST, seed=5)
    assert {"Metro", "Campus Canteen"} <= {e.merchant for e in student.expenses}


@pytest.mark.parametrize("profile", PROFILE_KEYS)
def test_typical_month_is_near_the_profile_budget(profile):
    """Calibration guard: median monthly total within ±20% of the budget across seeds."""
    totals = []
    for s in range(12):
        ds = generate(profile, date(2026, 5, 1), NOW, IST, seed=s)
        by_month = defaultdict(int)
        for e in ds.expenses:
            d = local_day(e)
            if d < date(2026, 11, 1):
                by_month[(d.year, d.month)] += e.amount_paise
        totals += by_month.values()
    budget = PROFILES[profile].budget_rupees * 100
    assert 0.8 * budget <= statistics.median(totals) <= 1.2 * budget


def test_goals_and_income():
    ds = generate("young_professional", date(2026, 7, 1), NOW, IST, seed=0)
    assert ds.income_pay_day in (1, 31)
    assert ds.income_paise == 6_500_000
    emergency = next(g for g in ds.goals if g.name == "Emergency fund")
    assert 0 < emergency.saved_paise <= emergency.target_paise


def test_validation():
    with pytest.raises(ValueError):
        generate("billionaire", START, NOW, IST, seed=1)
    with pytest.raises(ValueError):
        generate("student", date(2026, 12, 1), NOW, IST, seed=1)
    with pytest.raises(ValueError):
        generate("student", START, datetime(2026, 11, 4), IST, seed=1)
