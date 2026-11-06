"""GET /summary/morning: what the morning notification says for today or tomorrow (Phase 5D).

For tomorrow, the cycle facts are computed as at the start of that day, so "safe to spend" is
exactly what Home will show then if nothing else is spent today.
"""

from datetime import datetime, time, timedelta
from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.cycle import local_date
from app.domain.ledger import safe_to_spend
from app.domain.morning import DueBill, morning_text
from app.models import User, WishlistItem
from app.schemas.notify import DueBillOut, MorningSummaryOut
from app.services import cycles
from app.services.expenses import tz_of

Day = Literal["today", "tomorrow"]


def summary(
    db: Session, user: User, now: datetime, day: Day = "today", rephraser=None
) -> MorningSummaryOut:
    tz = tz_of(user)
    today = local_date(now, tz)
    target = today if day == "today" else today + timedelta(days=1)
    at = now if day == "today" else datetime.combine(target, time(0, 0), tz)
    f = cycles.facts(db, user, at)
    days_left = f.cycle.days_left(target)

    safe = deficit = None
    if f.budget_paise is not None:
        sts = safe_to_spend(
            budget_paise=f.budget_paise,
            spent_before_today_paise=f.spent_before_today_paise,
            unpaid_bills_paise=f.unpaid_bills_paise,
            bills_paid_today_paise=f.bills_paid_today_paise,
            spent_today_paise=f.spent_today_paise,
            days_left=days_left,
        )
        safe, deficit = sts.daily_allowance_paise, sts.deficit_paise

    due = [b for b in f.bills if b.due_date == target and b.status != "paid"]
    end_of_day = datetime.combine(target + timedelta(days=1), time(0, 0), tz)
    ready = len(
        db.scalars(
            select(WishlistItem.id).where(
                WishlistItem.user_id == user.id,
                WishlistItem.status == "waiting",
                WishlistItem.cooling_until < end_of_day,
            )
        ).all()
    )
    text = morning_text(
        has_budget=f.budget_paise is not None,
        safe_paise=safe,
        deficit_paise=deficit or 0,
        days_left=days_left,
        bills_due=[DueBill(b.name, b.amount_paise) for b in due],
        wishlist_ready=ready,
    )
    title, body, rephrased = text.title, text.body, False
    if rephraser is not None:
        worded = rephraser.rephrase(title, body, text.facts)
        if worded is not None:
            title, body, rephrased = worded.title, worded.body, True
    return MorningSummaryOut(
        for_date=target,
        title=title,
        body=body,
        rephrased=rephrased,
        has_budget=f.budget_paise is not None,
        safe_to_spend_paise=safe,
        deficit_paise=deficit or 0,
        days_left=days_left,
        bills_due=[
            DueBillOut(name=b.name, amount_paise=b.amount_paise, bill_type=b.bill_type) for b in due
        ],
        wishlist_ready=ready,
        facts=text.facts,
    )
