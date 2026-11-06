"""Robust z-score anomalies (median/MAD), insight templates and the number check."""

from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from app.domain import insights as tpl
from app.domain.anomalies import Txn, day_anomalies, robust_z, transaction_anomalies
from app.domain.anomaly_evaluation import evaluate, to_markdown

D0 = date(2026, 10, 1)


def chai(i: int, shop="Tea stall") -> Txn:
    """₹18 / ₹20 / ₹22 chai on consecutive days."""
    return Txn(("chai", i), D0 + timedelta(days=i), 2_000 + (i % 3 - 1) * 200, "food", shop)


def test_robust_z_uses_median_and_mad():
    z, median = robust_z(150, [100, 100, 110, 90, 105, 95])
    assert median == 100.0
    assert z == pytest.approx(0.6745 * 50 / 5)


def test_robust_z_falls_back_to_mean_absolute_deviation_and_gives_up_on_no_spread():
    # More than half the values equal the median → MAD 0 → MeanAD.
    z, _ = robust_z(200, [100, 100, 100, 100, 160])
    assert z == pytest.approx(100 / (1.253314 * 12))
    assert robust_z(200, [100, 100, 100]) == (None, 100.0)


def test_shop_baseline_first_then_category():
    history = [chai(i) for i in range(10)]
    history += [
        Txn(("dinner", i), D0 + timedelta(days=i), 60_000, "food", "Barbeque") for i in range(6)
    ]
    day = D0 + timedelta(days=20)
    candidates = [
        Txn("usual dinner", day, 60_000, "food", "Barbeque"),  # normal for that restaurant
        Txn("new place", day, 60_000, "food", "New Place"),  # no shop history → category
        Txn("big chai", day, 50_000, "food", "tea STALL "),  # same shop, any case/spaces
    ]
    flags = {f.txn.key: f for f in transaction_anomalies(history + candidates, candidates)}
    assert "usual dinner" not in flags
    assert flags["new place"].basis == "category" and flags["new place"].history == 16
    assert flags["big chai"].basis == "merchant" and flags["big chai"].median == 2_000
    assert flags["big chai"].ratio == 25


def test_only_earlier_purchases_count_and_need_enough_of_them():
    history = [chai(i) for i in range(10)]
    big = Txn("big", D0 + timedelta(days=4), 50_000, "food", "Tea stall")
    # Only 4 purchases before day 4: under 5 for the shop and under 8 for the category.
    assert transaction_anomalies(history + [big], [big]) == []
    # A huge purchase *after* the candidate never changes its verdict (no leakage).
    later = Txn("later", D0 + timedelta(days=12), 9_000_000, "food", "Tea stall")
    cand = Txn("cand", D0 + timedelta(days=11), 50_000, "food", "Tea stall")
    a = transaction_anomalies(history + [cand], [cand])
    b = transaction_anomalies(history + [cand, later], [cand])
    assert a == b and len(a) == 1


def test_three_times_and_hundred_rupees_rules():
    history = [chai(i) for i in range(10)]
    day = D0 + timedelta(days=15)
    small_but_odd = Txn("₹55 chai", day, 5_500, "food", "Tea stall")  # z huge, 2.75×
    three_times_tiny = Txn("₹60", day, 6_000, "food", "Tea stall")  # 3× but only ₹40 more
    both = [small_but_odd, three_times_tiny]
    flags = transaction_anomalies(history + both, both)
    assert flags == []
    assert len(transaction_anomalies(history, [three_times_tiny], min_extra=0)) == 1


def test_day_anomalies_ignore_zero_days_in_the_baseline():
    # Food on every other day, ₹200 ± 20; then a ₹2,000 day.
    totals = {D0 + timedelta(days=2 * i): 20_000 + (i % 3 - 1) * 2_000 for i in range(12)}
    big_day = D0 + timedelta(days=30)
    totals[big_day] = 200_000
    [flag] = day_anomalies({"food": totals}, [big_day, big_day - timedelta(days=1)])
    assert flag.day == big_day and flag.median == 20_000 and flag.history == 12
    assert flag.ratio == 10


# ---------- templates ----------


def all_text(d: tpl.Draft) -> list[tuple[str, dict]]:
    out = [(d.title, d.facts), (d.body, d.facts)]
    if d.counterfactual:
        out.append((d.counterfactual.text, d.counterfactual.facts))
    return out


def test_every_template_only_mentions_numbers_from_its_facts():
    day = date(2026, 11, 3)
    drafts = [
        tpl.unusual_purchase(
            key="a",
            amount=240_000,
            median=18_000,
            ratio=13.3,
            day=day,
            shop="Croma",
            category="Shopping",
            basis="category",
            window_days=90,
            source_id=1,
        ),
        tpl.unusual_purchase(
            key="b",
            amount=180_000,
            median=41_000,
            ratio=4.39,
            day=day,
            shop="Swiggy",
            category="Food",
            basis="merchant",
            window_days=90,
            source_id=1,
        ),
        tpl.unusual_day(
            key="c",
            total=320_000,
            median=64_000,
            ratio=5,
            day=day,
            category="Food",
            window_days=56,
            source_ids=[1, 2, 3],
        ),
        tpl.category_trend(
            key="d",
            category="Food",
            current=400_000,
            previous=200_000,
            day_of_cycle=10,
            days_left=21,
            source_ids=[1],
        ),
        tpl.category_trend(
            key="e",
            category="Transport",
            current=50_000,
            previous=120_000,
            day_of_cycle=10,
            days_left=21,
            source_ids=[1],
        ),
        tpl.category_over_limit(
            key="f", category="Food", spent=150_000, limit=100_000, days_left=27, source_ids=[1]
        ),
        tpl.category_on_pace(
            key="g",
            category="Transport",
            spent=200_000,
            limit=300_000,
            per_day=22_222,
            projected=644_440,
            cycle_end=date(2026, 11, 30),
            days_left=21,
            source_ids=[1],
        ),
    ]
    for d in drafts:
        for text, facts in all_text(d):
            assert tpl.unverified_numbers(text, facts) == [], text
    assert drafts[0].body == (
        "₹2,400 on 3 Nov is 13× your typical Shopping purchase (usually ₹180, last 90 days)."
    )
    assert drafts[1].body.startswith("₹1,800 on 3 Nov is 4.4× your usual Swiggy spend")
    assert drafts[3].title == "Food is up ₹2,000" and drafts[3].severity == "warn"
    assert drafts[3].counterfactual.text == (
        "At last cycle's pace you'd have ₹2,000 more left: about ₹95 a day more for the "
        "21 days left."
    )
    assert drafts[4].title == "Transport is down ₹700" and drafts[4].severity == "good"
    assert drafts[4].counterfactual is None
    assert drafts[5].severity == "alert"


def test_the_number_check_catches_invented_numbers():
    facts = {"amount": "₹2,400", "date": "3 Nov"}
    assert tpl.unverified_numbers("You spent ₹2,400 on 3 Nov.", facts) == []
    assert tpl.unverified_numbers("You spent ₹2,500, 20% more.", facts) == ["2,500", "20"]


def test_formatting_helpers():
    assert tpl.times(3.0) == "3×" and tpl.times(4.39) == "4.4×" and tpl.times(13.3) == "13×"
    assert tpl.plural(1, "day") == "1 day" and tpl.plural(3, "day") == "3 days"
    assert tpl.weekday_day_month(date(2026, 10, 31)) == "Sat, 31 Oct"


# ---------- offline evaluation (small, to prove it runs and is deterministic) ----------


def test_anomaly_evaluation_is_deterministic_and_reports_every_method():
    now = datetime(2026, 11, 4, 6, 30, tzinfo=UTC)
    args = (["student"], 2, 90, 2000, now, ZoneInfo("Asia/Kolkata"))
    a, b = evaluate(*args), evaluate(*args)
    text = to_markdown(a, 2, 90, 2000)
    assert text == to_markdown(b, 2, 90, 2000)
    assert a["student"].planted == 10
    assert "**shipped**" in text and "IsolationForest" in text
    shipped = a["student"].scores["mad"]
    assert shipped.tp + shipped.fn == 10  # every planted purchase was judged
