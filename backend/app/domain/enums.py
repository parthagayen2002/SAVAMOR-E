"""Pure enums shared by the domain layer, ORM models and API schemas."""

from enum import StrEnum


class ExpenseKind(StrEnum):
    VARIABLE = "variable"  # day-to-day spend; the only kind forecasting trains on
    COMMITTED = "committed"  # pays a known bill (rent, subscription, fee)
    ONE_OFF = "one_off"  # counts toward spend, excluded from forecast training


class ExpenseSource(StrEnum):
    MANUAL = "manual"
    NL = "nl"
    SMS = "sms"
    CSV = "csv"
    BILL = "bill"  # a photographed bill, read on the phone (D34)
    RECURRING = "recurring"


class Frequency(StrEnum):
    """Superset used by both recurring expenses and income sources (each allows a subset)."""

    MONTHLY = "monthly"
    WEEKLY = "weekly"
    BIWEEKLY = "biweekly"
    YEARLY = "yearly"
    ONE_TIME = "one_time"


RECURRING_FREQUENCIES = {Frequency.MONTHLY, Frequency.WEEKLY, Frequency.YEARLY}
INCOME_FREQUENCIES = {Frequency.MONTHLY, Frequency.WEEKLY, Frequency.BIWEEKLY, Frequency.ONE_TIME}
