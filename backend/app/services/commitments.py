"""EMIs and insurance at a glance (Phase 5E). Both are bills (`recurring_expenses.bill_type`), so
they are already set aside before safe-to-spend; this adds the loan and policy view."""

from datetime import datetime

from app.domain.commitments import emi_progress, monthly_equivalent, next_due, per_year
from app.domain.cycle import local_date
from app.models import User
from app.schemas.commitments import CommitmentsOut, CommitmentTotals, EmiOut, InsuranceOut
from app.services.expenses import tz_of
from app.services.recurring import list_rules, schedule_of


def overview(db, user: User, now: datetime) -> CommitmentsOut:
    today = local_date(now, tz_of(user))
    rules = [r for r in list_rules(db, user) if r.is_active]
    emis, insurance = [], []
    for r in rules:
        if r.bill_type == "emi":
            p = emi_progress(schedule_of(r), r.amount_paise, today, r.emi_total)
            emis.append(
                EmiOut(
                    id=r.id,
                    name=r.name,
                    provider=r.provider,
                    amount_paise=r.amount_paise,
                    loan_amount_paise=r.loan_amount_paise,
                    due_day=r.due_day,
                    total=p.total,
                    done=p.done,
                    left=p.left,
                    left_paise=p.left_paise,
                    next_due=p.next_due,
                    last_due=p.last_due,
                    is_synthetic=r.is_synthetic,
                )
            )
        elif r.bill_type == "insurance":
            insurance.append(
                InsuranceOut(
                    id=r.id,
                    name=r.name,
                    provider=r.provider,
                    premium_paise=r.amount_paise,
                    frequency=r.frequency.value,
                    cover_paise=r.cover_paise,
                    next_due=next_due(schedule_of(r), today),
                    yearly_paise=r.amount_paise * per_year(r.frequency),
                    monthly_paise=monthly_equivalent(r.amount_paise, r.frequency),
                    end_date=r.end_date,
                    is_synthetic=r.is_synthetic,
                )
            )
    running = [e for e in emis if e.left > 0]
    emis.sort(key=lambda e: (e.left == 0, e.next_due or today))
    insurance.sort(key=lambda i: (i.next_due is None, i.next_due or today))
    return CommitmentsOut(
        emis=emis,
        insurance=insurance,
        totals=CommitmentTotals(
            emi_monthly_paise=sum(e.amount_paise for e in running),
            emi_left_paise=sum(e.left_paise for e in running),
            debt_free_on=max((e.last_due for e in running if e.last_due), default=None),
            insurance_yearly_paise=sum(i.yearly_paise for i in insurance),
            insurance_monthly_paise=sum(i.monthly_paise for i in insurance),
            cover_paise=sum(i.cover_paise or 0 for i in insurance),
        ),
    )
