"""Insight wording from verified facts (PLAN.md §3–4, "insights + sources").

Every insight is built in two steps:
1. `facts`: the display strings of the numbers it is allowed to mention ("₹2,400", "13×", "31 Oct").
2. `title` / `body`: a fixed template that only uses those strings.

`unverified_numbers` checks a text against its facts: every number written in the text must
appear in a fact. Templates are tested with it today; in Phase 5 the same check rejects an LLM
rephrasing that invents a number (and the template text is used instead).
"""

import re
from dataclasses import dataclass, field
from datetime import date
from typing import Literal

from app.domain.money import format_rupees

InsightType = Literal["anomaly", "trend", "category_overrun"]
Severity = Literal["alert", "warn", "good"]
SEVERITY_RANK = {"alert": 0, "warn": 1, "good": 2}

_NUMBER = re.compile(r"\d+(?:[.,]\d+)*")


def numbers_in(text: str) -> list[str]:
    return _NUMBER.findall(text)


def unverified_numbers(text: str, facts: dict[str, str]) -> list[str]:
    """Numbers in `text` that no fact contains (empty list = every number is backed by a fact)."""
    allowed = {n for value in facts.values() for n in numbers_in(str(value))}
    return [n for n in numbers_in(text) if n not in allowed]


@dataclass(frozen=True)
class Counterfactual:
    text: str
    facts: dict[str, str]


@dataclass(frozen=True)
class Draft:
    key: str  # stable identity, e.g. "trend:<category>:<cycle start>"
    type: InsightType
    severity: Severity
    title: str
    body: str
    facts: dict[str, str]
    impact_paise: int  # for ordering within a severity
    counterfactual: Counterfactual | None = None
    sources_label: str = ""
    source_ids: list = field(default_factory=list)  # expense ids, most relevant first


# ---------- formatting ----------


def times(ratio: float) -> str:
    """3.4 → '3.4×', 13.2 → '13×'."""
    if ratio >= 10:
        return f"{ratio:.0f}×"
    return f"{ratio:.1f}".rstrip("0").rstrip(".") + "×"


def day_month(d: date) -> str:
    return f"{d.day} {d:%b}"


def weekday_day_month(d: date) -> str:
    return f"{d:%a}, {d.day} {d:%b}"


def percent(x: float) -> str:
    return f"{round(x * 100)}%"


def plural(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


# ---------- templates ----------


def unusual_purchase(
    *,
    key: str,
    amount: int,
    median: float,
    ratio: float,
    day: date,
    shop: str | None,
    category: str,
    basis: str,
    window_days: int,
    source_id,
) -> Draft:
    where = shop or category
    facts = {
        "amount": format_rupees(amount),
        "where": where,
        "date": day_month(day),
        "ratio": times(ratio),
        "usual": format_rupees(round(median)),
        "category": category,
        "window": plural(window_days, "day"),
        "basis": basis,
    }
    if basis == "merchant":
        usual = f"your usual {where} spend"
    else:
        usual = f"your typical {category} purchase"
    return Draft(
        key=key,
        type="anomaly",
        severity="warn",
        title=f"Unusual: {facts['amount']} at {where}",
        body=(
            f"{facts['amount']} on {facts['date']} is {facts['ratio']} {usual} "
            f"(usually {facts['usual']}, last {facts['window']})."
        ),
        facts=facts,
        impact_paise=round(amount - median),
        sources_label="The purchase",
        source_ids=[source_id],
    )


def unusual_day(
    *,
    key: str,
    total: int,
    median: float,
    ratio: float,
    day: date,
    category: str,
    window_days: int,
    source_ids: list,
) -> Draft:
    facts = {
        "total": format_rupees(total),
        "category": category,
        "date": weekday_day_month(day),
        "ratio": times(ratio),
        "usual": format_rupees(round(median)),
        "window": plural(window_days // 7, "week"),
        "purchases": plural(len(source_ids), "purchase"),
    }
    return Draft(
        key=key,
        type="anomaly",
        severity="warn",
        title=f"Big {category} day: {facts['total']}",
        body=(
            f"On {facts['date']} you spent {facts['total']} on {category} "
            f"({facts['purchases']}), {facts['ratio']} a typical {category} day "
            f"({facts['usual']}, last {facts['window']})."
        ),
        facts=facts,
        impact_paise=round(total - median),
        sources_label=f"{category} on {facts['date']}",
        source_ids=source_ids,
    )


def category_trend(
    *,
    key: str,
    category: str,
    current: int,
    previous: int,
    day_of_cycle: int,
    days_left: int,
    source_ids: list,
) -> Draft:
    change = current - previous
    up = change > 0
    facts = {
        "category": category,
        "current": format_rupees(current),
        "previous": format_rupees(previous),
        "change": format_rupees(abs(change)),
        "change_percent": percent(abs(change) / previous),
        "day": str(day_of_cycle),
    }
    counterfactual = None
    if up and days_left > 0:
        cf = {
            "change": facts["change"],
            "per_day": format_rupees(change // days_left),
            "days_left": plural(days_left, "day"),
        }
        counterfactual = Counterfactual(
            text=(
                f"At last cycle's pace you'd have {cf['change']} more left: about "
                f"{cf['per_day']} a day more for the {cf['days_left']} left."
            ),
            facts=cf,
        )
    return Draft(
        key=key,
        type="trend",
        severity="warn" if up else "good",
        title=f"{category} is {'up' if up else 'down'} {facts['change']}",
        body=(
            f"{facts['current']} on {category} by day {facts['day']} of this cycle, against "
            f"{facts['previous']} by the same day last cycle "
            f"({facts['change_percent']} {'more' if up else 'less'})."
        ),
        facts=facts,
        impact_paise=abs(change),
        counterfactual=counterfactual,
        sources_label=f"{category} this cycle",
        source_ids=source_ids,
    )


def category_over_limit(
    *, key: str, category: str, spent: int, limit: int, days_left: int, source_ids: list
) -> Draft:
    facts = {
        "category": category,
        "spent": format_rupees(spent),
        "limit": format_rupees(limit),
        "over": format_rupees(spent - limit),
        "days_left": plural(days_left, "day"),
    }
    return Draft(
        key=key,
        type="category_overrun",
        severity="alert",
        title=f"{category} is over its limit",
        body=(
            f"{facts['spent']} spent against a {facts['limit']} limit: {facts['over']} over, "
            f"with {facts['days_left']} left in the cycle."
        ),
        facts=facts,
        impact_paise=spent - limit,
        sources_label=f"{category} this cycle",
        source_ids=source_ids,
    )


def category_on_pace(
    *,
    key: str,
    category: str,
    spent: int,
    limit: int,
    per_day: int,
    projected: int,
    cycle_end: date,
    days_left: int,
    source_ids: list,
) -> Draft:
    facts = {
        "category": category,
        "spent": format_rupees(spent),
        "limit": format_rupees(limit),
        "per_day": format_rupees(per_day),
        "projected": format_rupees(projected),
        "over": format_rupees(projected - limit),
        "end": day_month(cycle_end),
    }
    cf = {
        "left_per_day": format_rupees(max(0, limit - spent) // days_left),
        "days_left": plural(days_left, "day"),
        "category": category,
    }
    return Draft(
        key=key,
        type="category_overrun",
        severity="warn",
        title=f"{category} is on pace to pass its limit",
        body=(
            f"{facts['spent']} spent so far. At this pace (about {facts['per_day']} a day) it "
            f"reaches {facts['projected']} by {facts['end']}, {facts['over']} over the "
            f"{facts['limit']} limit."
        ),
        facts=facts,
        impact_paise=projected - limit,
        counterfactual=Counterfactual(
            text=(
                f"Staying within the limit leaves {cf['left_per_day']} a day for {category} "
                f"for the {cf['days_left']} left."
            ),
            facts=cf,
        ),
        sources_label=f"{category} this cycle",
        source_ids=source_ids,
    )
