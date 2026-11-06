"""The morning summary's wording (Phase 5D), from verified facts only. Pure functions.

Every number in the title and body comes from `facts`, so the AI rewording (if enabled) can be
checked against the same facts with `insights.unverified_numbers`.
"""

from dataclasses import dataclass

from app.domain.money import format_rupees

GENERIC_PUSH_TITLE = "☀️ Good morning"
GENERIC_PUSH_BODY = "See what's safe to spend today."


@dataclass(frozen=True)
class DueBill:
    name: str
    amount_paise: int


@dataclass(frozen=True)
class MorningText:
    title: str
    body: str
    facts: dict[str, str]


def morning_text(
    *,
    has_budget: bool,
    safe_paise: int | None,
    deficit_paise: int,
    days_left: int,
    bills_due: list[DueBill],
    wishlist_ready: int,
) -> MorningText:
    facts: dict[str, str] = {"days_left": str(days_left)}
    if not has_budget:
        title = "☀️ Good morning"
        lines = ["Set a monthly budget to see what's safe to spend each day."]
    elif deficit_paise > 0:
        facts["deficit"] = format_rupees(deficit_paise)
        title = "☀️ Nothing extra is safe to spend today"
        lines = [f"This cycle is {facts['deficit']} over budget, so any spending adds to it."]
    else:
        facts["safe"] = format_rupees(safe_paise or 0)
        title = f"☀️ {facts['safe']} is safe to spend today"
        lines = []

    if len(bills_due) == 1:
        b = bills_due[0]
        facts |= {"bill": b.name, "bill_amount": format_rupees(b.amount_paise)}
        lines.append(f"{b.name} ({facts['bill_amount']}) is due today.")
    elif bills_due:
        facts |= {
            "bills_count": str(len(bills_due)),
            "bills_total": format_rupees(sum(b.amount_paise for b in bills_due)),
        }
        lines.append(f"{facts['bills_count']} bills are due today: {facts['bills_total']}.")

    if wishlist_ready:
        facts["wishlist_ready"] = str(wishlist_ready)
        item = "item is" if wishlist_ready == 1 else "items are"
        lines.append(f"{wishlist_ready} wishlist {item} ready to decide.")

    if has_budget and not bills_due and not wishlist_ready:
        day = "day" if days_left == 1 else "days"
        lines.append(f"{days_left} {day} left in this cycle.")
    return MorningText(title=title, body=" ".join(lines), facts=facts)
