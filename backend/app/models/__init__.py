"""Import every model so `Base.metadata` is complete for Alembic and tests."""

from app.models.budget import BudgetPlan, CategoryBudget
from app.models.category import Category
from app.models.device import Device
from app.models.enums import ExpenseKind, ExpenseSource, Frequency
from app.models.expense import Expense, Tag, expense_tags
from app.models.forecast import BacktestRun
from app.models.imports import ImportBatch, ImportRow, MerchantRule
from app.models.income import IncomeSource
from app.models.insight import InsightDismissal
from app.models.recurring import RecurringExpense
from app.models.savings import SavingsGoal
from app.models.savings_plan import SavingsEntry, SavingsPlan
from app.models.trip import Trip, TripExpense, TripKind
from app.models.user import AuthFailure, RefreshToken, User
from app.models.wishlist import WishlistItem

__all__ = [
    "AuthFailure",
    "BacktestRun",
    "BudgetPlan",
    "Category",
    "CategoryBudget",
    "Device",
    "Expense",
    "ExpenseKind",
    "ExpenseSource",
    "Frequency",
    "ImportBatch",
    "ImportRow",
    "IncomeSource",
    "InsightDismissal",
    "MerchantRule",
    "RecurringExpense",
    "RefreshToken",
    "SavingsEntry",
    "SavingsGoal",
    "SavingsPlan",
    "Tag",
    "Trip",
    "TripExpense",
    "TripKind",
    "User",
    "WishlistItem",
    "expense_tags",
]
