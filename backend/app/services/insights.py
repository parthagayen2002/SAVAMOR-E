"""GET /insights: findings about this cycle, each with the expenses behind it ("Why?").

Rebuilt from the current data on every request (cheap: a few hundred rows). Nothing but
dismissals is stored. Three kinds:

- anomaly: an unusual purchase, or an unusual day in a category (domain/anomalies.py);
- trend: a category up or down against the same day of last cycle;
- category_overrun: over a category limit, or on pace to pass it.
"""

import hashlib
from collections import defaultdict
from datetime import datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session, selectinload

from app.domain import insights as tpl
from app.domain.anomalies import (
    DAY_WINDOW_DAYS,
    TXN_WINDOW_DAYS,
    Txn,
    day_anomalies,
    transaction_anomalies,
)
from app.domain.cycle import local_date, local_range_to_utc, previous_cycle
from app.domain.enums import ExpenseKind
from app.errors import NotFound
from app.models import Category, Expense, InsightDismissal, User
from app.schemas.insights import CounterfactualOut, InsightCategory, InsightOut, InsightsOut
from app.services import cycles
from app.services.expenses import to_out

MAX_ANOMALIES = 3
MAX_TRENDS = 3
MAX_SOURCES = 30
TREND_MIN_DAY = 5  # too early in a cycle, every change looks big
TREND_MIN_CHANGE_PAISE = 50_000  # ₹500
TREND_MIN_SHARE = 0.25
PACE_MIN_DAYS = 3
MIN_PURCHASES = 3  # "a pace" or "a trend" from one or two purchases is just noise


def insight_id(user: User, key: str) -> str:
    return hashlib.sha256(f"{user.id}|{key}".encode()).hexdigest()[:20]


def _drafts(db: Session, user: User, now: datetime):
    """(cycle facts, drafts, expenses by id, category of each draft key)."""
    f = cycles.facts(db, user, now)
    tz, today, cycle = f.tz, f.today, f.cycle
    prev = previous_cycle(cycle, user.cycle_start_day)
    window_start = min(prev.start, cycle.start - timedelta(days=TXN_WINDOW_DAYS))
    start, end = local_range_to_utc(window_start, today, tz)
    rows = db.scalars(
        select(Expense)
        .where(
            Expense.user_id == user.id,
            Expense.deleted_at.is_(None),
            Expense.spent_at >= start,
            Expense.spent_at < end,
        )
        .options(selectinload(Expense.category), selectinload(Expense.tags))
    ).all()
    by_id = {e.id: e for e in rows}
    day_of = {e.id: local_date(e.spent_at, tz) for e in rows}
    names = {e.category_id: e.category.name for e in rows}
    missing = {cl.category_id for cl in f.plan.category_limits} - set(names) if f.plan else set()
    if missing:
        names.update(
            {c.id: c.name for c in db.scalars(select(Category).where(Category.id.in_(missing)))}
        )

    def biggest(ids) -> list:
        return sorted(ids, key=lambda i: (-by_id[i].amount_paise, by_id[i].spent_at))

    in_cycle = [e for e in rows if cycle.start <= day_of[e.id] <= today]
    variable = [e for e in rows if e.kind == ExpenseKind.VARIABLE]
    drafts: list[tpl.Draft] = []
    subject: dict[str, object] = {}  # draft key → category id

    # ----- anomalies: single purchases and whole days, this cycle only -----
    txns = [Txn(e.id, day_of[e.id], e.amount_paise, e.category_id, e.merchant) for e in variable]
    candidates = [t for t in txns if t.day >= cycle.start]
    found: list[tuple[float, tpl.Draft]] = []
    flagged_days = set()
    for fl in transaction_anomalies(txns, candidates):
        e = by_id[fl.txn.key]
        flagged_days.add((e.category_id, fl.txn.day))
        subject[f"anomaly:txn:{e.id}"] = e.category_id
        found.append(
            (
                fl.z,
                tpl.unusual_purchase(
                    key=f"anomaly:txn:{e.id}",
                    amount=e.amount_paise,
                    median=fl.median,
                    ratio=fl.ratio,
                    day=fl.txn.day,
                    shop=e.merchant,
                    category=names[e.category_id],
                    basis=fl.basis,
                    window_days=TXN_WINDOW_DAYS,
                    source_id=e.id,
                ),
            )
        )
    daily: dict = defaultdict(lambda: defaultdict(int))
    day_ids: dict = defaultdict(list)
    for e in variable:
        daily[e.category_id][day_of[e.id]] += e.amount_paise
        day_ids[(e.category_id, day_of[e.id])].append(e.id)
    cycle_days = [cycle.start + timedelta(days=i) for i in range((today - cycle.start).days + 1)]
    for fl in day_anomalies(daily, cycle_days):
        if (fl.category, fl.day) in flagged_days:  # already explained by one purchase
            continue
        subject[f"anomaly:day:{fl.category}:{fl.day}"] = fl.category
        found.append(
            (
                fl.z,
                tpl.unusual_day(
                    key=f"anomaly:day:{fl.category}:{fl.day}",
                    total=fl.total,
                    median=fl.median,
                    ratio=fl.ratio,
                    day=fl.day,
                    category=names[fl.category],
                    window_days=DAY_WINDOW_DAYS,
                    source_ids=biggest(day_ids[(fl.category, fl.day)]),
                ),
            )
        )
    found.sort(key=lambda x: -x[0])
    drafts += [d for _, d in found[:MAX_ANOMALIES]]

    # ----- category limits -----
    over_limit = set()
    cat_ids: dict = defaultdict(list)
    for e in in_cycle:
        cat_ids[e.category_id].append(e.id)
    days_left = cycle.days_left(today)
    for cl in f.plan.category_limits if f.plan else []:
        ids = cat_ids.get(cl.category_id, [])
        spent = sum(by_id[i].amount_paise for i in ids)
        name = names[cl.category_id]
        key = f"overrun:{cl.category_id}:{cycle.start}"
        subject[key] = cl.category_id
        if spent > cl.limit_paise:
            over_limit.add(cl.category_id)
            drafts.append(
                tpl.category_over_limit(
                    key=key,
                    category=name,
                    spent=spent,
                    limit=cl.limit_paise,
                    days_left=days_left,
                    source_ids=biggest(ids),
                )
            )
        elif f.days_elapsed >= PACE_MIN_DAYS and len(ids) >= MIN_PURCHASES:
            before_today = sum(by_id[i].amount_paise for i in ids if day_of[i] < today)
            per_day = before_today // f.days_elapsed
            projected = spent + per_day * (days_left - 1)
            if projected > cl.limit_paise:
                over_limit.add(cl.category_id)
                drafts.append(
                    tpl.category_on_pace(
                        key=key,
                        category=name,
                        spent=spent,
                        limit=cl.limit_paise,
                        per_day=per_day,
                        projected=projected,
                        cycle_end=cycle.end,
                        days_left=days_left,
                        source_ids=biggest(ids),
                    )
                )

    # ----- trends: day-to-day spending vs the same day of last cycle -----
    day_n = (today - cycle.start).days + 1
    prev_through = min(prev.start + timedelta(days=day_n - 1), prev.end)
    current: dict = defaultdict(int)
    previous: dict = defaultdict(int)
    current_ids: dict = defaultdict(list)
    previous_count: dict = defaultdict(int)
    for e in variable:
        d = day_of[e.id]
        if cycle.start <= d <= today:
            current[e.category_id] += e.amount_paise
            current_ids[e.category_id].append(e.id)
        elif prev.start <= d <= prev_through:
            previous[e.category_id] += e.amount_paise
            previous_count[e.category_id] += 1
    trends = []
    if day_n >= TREND_MIN_DAY and previous:
        for cid in set(current) | set(previous):
            cur, old = current[cid], previous[cid]
            change = cur - old
            count = max(len(current_ids[cid]), previous_count[cid])
            if old == 0 or cur == 0 or count < MIN_PURCHASES or cid in over_limit:
                continue
            if abs(change) >= max(TREND_MIN_CHANGE_PAISE, TREND_MIN_SHARE * old):
                subject[f"trend:{cid}:{cycle.start}"] = cid
                trends.append(
                    tpl.category_trend(
                        key=f"trend:{cid}:{cycle.start}",
                        category=names[cid],
                        current=cur,
                        previous=old,
                        day_of_cycle=day_n,
                        days_left=days_left,
                        source_ids=biggest(current_ids[cid]),
                    )
                )
    trends.sort(key=lambda d: -d.impact_paise)
    drafts += trends[:MAX_TRENDS]

    drafts.sort(key=lambda d: (tpl.SEVERITY_RANK[d.severity], -d.impact_paise))
    categories = {k: InsightCategory(id=cid, name=names[cid]) for k, cid in subject.items()}
    return f, drafts, by_id, categories


def _counterfactual(d: tpl.Draft) -> CounterfactualOut | None:
    cf = d.counterfactual
    return CounterfactualOut(text=cf.text, facts=cf.facts) if cf else None


def list_insights(
    db: Session, user: User, now: datetime, include_dismissed: bool = False, rephraser=None
) -> InsightsOut:
    f, drafts, by_id, categories = _drafts(db, user, now)
    dismissed = set(
        db.scalars(select(InsightDismissal.insight_id).where(InsightDismissal.user_id == user.id))
    )
    out = []
    hidden = 0
    for d in drafts:
        iid = insight_id(user, d.key)
        is_dismissed = iid in dismissed
        if is_dismissed:
            hidden += 1
            if not include_dismissed:
                continue
        out.append(
            InsightOut(
                id=iid,
                type=d.type,
                severity=d.severity,
                title=d.title,
                body=d.body,
                facts=d.facts,
                category=categories.get(d.key),
                counterfactual=_counterfactual(d),
                sources_label=d.sources_label,
                sources=[to_out(by_id[i], f.tz) for i in d.source_ids[:MAX_SOURCES]],
                sources_total=len(d.source_ids),
                dismissed=is_dismissed,
            )
        )
    if rephraser is not None:
        from app.services.rephrase import rephrase_many

        worded = rephrase_many(rephraser, [(i.title, i.body, i.facts) for i in out])
        for item, w in zip(out, worded, strict=True):
            if w is not None:
                item.title, item.body, item.body_source = w.title, w.body, "ai"
    return InsightsOut(
        cycle_start=f.cycle.start,
        cycle_end=f.cycle.end,
        today=f.today,
        insights=out,
        dismissed_count=hidden,
    )


def dismiss(db: Session, user: User, iid: str, now: datetime) -> None:
    """Hide an insight that is currently shown. Idempotent."""
    drafts = _drafts(db, user, now)[1]
    if iid not in {insight_id(user, d.key) for d in drafts}:
        raise NotFound("No such insight right now", code="insight_not_found")
    if db.get(InsightDismissal, (user.id, iid)) is None:
        db.add(InsightDismissal(user_id=user.id, insight_id=iid, dismissed_at=now))
        db.commit()


def restore_all(db: Session, user: User) -> int:
    """Show every dismissed insight again."""
    n = db.execute(delete(InsightDismissal).where(InsightDismissal.user_id == user.id)).rowcount
    db.commit()
    return n
