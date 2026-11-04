"""Spending personas for the synthetic data generator.

Every number here is an assumption chosen to look like an Indian student or young professional
in a metro city (2026 prices). They are NOT measured from real users and the generated data is
always labelled "Demo data". Rates were calibrated so a typical month lands near the budget:
see tests/domain/test_synthetic.py for the asserted ranges.
"""

from dataclasses import dataclass, field
from typing import Literal

Rounding = Literal["rupee", "ten", "retail"]


@dataclass(frozen=True)
class SpendTemplate:
    """One kind of everyday purchase, e.g. "delivery dinner"."""

    key: str
    category: str  # system category name
    merchants: tuple[tuple[str, float], ...]  # (name, relative weight)
    rate: float  # expected purchases per ordinary day
    median_rupees: float = 100  # lognormal median of the amount
    sigma: float = 0.5  # lognormal spread; larger = more varied amounts
    min_rupees: int = 10
    max_rupees: int = 5_000
    fixed_prices: tuple[int, ...] = ()  # if set, pick one of these instead (e.g. metro fares)
    hours: tuple[tuple[int, int, float], ...] = ((9, 21, 1.0),)  # (from, to-exclusive, weight)
    weekday_factor: float = 1.0
    weekend_factor: float = 1.0
    payday_sensitivity: float = 0.0  # 0 = ignores payday; 1 = full payday bump; 2 = double
    festive: bool = False  # boosted in the Diwali shopping window
    rounding: Rounding = "rupee"
    tags: tuple[str, ...] = ()


@dataclass(frozen=True)
class BillTemplate:
    key: str
    name: str
    amount_rupees: int
    due_day: int
    merchant: str
    category: str = "Bills & subscriptions"
    sometimes_late: bool = False  # most recent bill may be left unpaid → shows as overdue


@dataclass(frozen=True)
class OneOffTemplate:
    note: str
    category: str
    merchants: tuple[str, ...]
    min_rupees: int
    max_rupees: int


@dataclass(frozen=True)
class Profile:
    key: str
    label: str
    description: str
    income_name: str
    income_rupees: int
    payday_rules: tuple[Literal["first", "last_working_day"], ...]  # one is picked by the seed
    bills: tuple[BillTemplate, ...]
    templates: tuple[SpendTemplate, ...]
    one_offs: tuple[OneOffTemplate, ...]
    one_off_monthly_probability: float
    zero_spend_weekday: float  # chance a weekday has no variable spending at all
    zero_spend_weekend: float
    payday_bump: float  # extra spending multiplier on payday, fading over ~4 days
    month_end_squeeze: float  # multiplier in the last 5 days before the next payday
    budget_rupees: int
    category_limits_rupees: dict[str, int] = field(default_factory=dict)
    goals: tuple[tuple[str, int, int], ...] = ()  # (name, target ₹, monthly contribution ₹)


EVENING = ((19, 20, 0.15), (20, 24, 0.85))

STUDENT = Profile(
    key="student",
    label="College student (hostel/PG)",
    description="₹15,000 pocket money on the 1st, PG rent, food- and transport-heavy spending.",
    income_name="Pocket money",
    income_rupees=15_000,
    payday_rules=("first",),
    bills=(
        BillTemplate("pg_rent", "PG rent", 5_500, 5, "Sai Krupa PG"),
        BillTemplate("mobile", "Mobile recharge", 299, 12, "Jio"),
        BillTemplate("spotify", "Spotify Student", 59, 18, "Spotify"),
    ),
    templates=(
        SpendTemplate(
            "chai",
            "Food",
            (("Campus Canteen", 0.4), ("Chai Point", 0.2), ("Tea stall", 0.4)),
            rate=0.85,
            median_rupees=30,
            sigma=0.4,
            max_rupees=150,
            hours=((10, 12, 0.4), (16, 19, 0.5), (21, 23, 0.1)),
            weekend_factor=0.7,
        ),
        SpendTemplate(
            "meals",
            "Food",
            (("Campus Canteen", 0.5), ("Mess extra", 0.2), ("Haldiram's", 0.1), ("Dhaba", 0.2)),
            rate=0.45,
            median_rupees=110,
            sigma=0.4,
            min_rupees=40,
            max_rupees=400,
            hours=((12, 15, 0.6), (19, 22, 0.4)),
        ),
        SpendTemplate(
            "delivery",
            "Food",
            (("Swiggy", 0.55), ("Zomato", 0.45)),
            rate=0.11,
            median_rupees=230,
            sigma=0.35,
            min_rupees=120,
            max_rupees=700,
            hours=EVENING,
            weekend_factor=1.9,
            payday_sensitivity=1.0,
            tags=("delivery",),
        ),
        SpendTemplate(
            "groceries",
            "Food",
            (("Blinkit", 0.5), ("Zepto", 0.3), ("Kirana store", 0.2)),
            rate=0.09,
            median_rupees=150,
            sigma=0.5,
            min_rupees=40,
            max_rupees=900,
            hours=((17, 22, 1.0),),
            tags=("groceries",),
        ),
        SpendTemplate(
            "metro",
            "Transport",
            (("Metro", 1.0),),
            rate=0.45,
            fixed_prices=(10, 20, 30, 40),
            hours=((8, 10, 0.5), (17, 20, 0.5)),
            weekday_factor=1.1,
            weekend_factor=0.5,
        ),
        SpendTemplate(
            "auto",
            "Transport",
            (("Auto", 0.6), ("Rapido", 0.4)),
            rate=0.25,
            median_rupees=60,
            sigma=0.4,
            min_rupees=25,
            max_rupees=250,
            hours=((8, 11, 0.4), (17, 22, 0.6)),
            weekday_factor=1.1,
            weekend_factor=0.7,
        ),
        SpendTemplate(
            "cab",
            "Transport",
            (("Uber", 0.55), ("Ola", 0.45)),
            rate=0.04,
            median_rupees=210,
            sigma=0.4,
            min_rupees=90,
            max_rupees=700,
            hours=((18, 24, 1.0),),
            weekday_factor=0.7,
            weekend_factor=2.0,
        ),
        SpendTemplate(
            "shopping",
            "Shopping",
            (("Amazon", 0.35), ("Flipkart", 0.3), ("Myntra", 0.2), ("Meesho", 0.15)),
            rate=0.035,
            median_rupees=550,
            sigma=0.6,
            min_rupees=149,
            max_rupees=2_500,
            hours=((13, 24, 1.0),),
            payday_sensitivity=1.5,
            festive=True,
            rounding="retail",
        ),
        SpendTemplate(
            "fun",
            "Entertainment",
            (("BookMyShow", 0.4), ("PVR INOX", 0.3), ("Steam", 0.1), ("Gaming cafe", 0.2)),
            rate=0.035,
            median_rupees=280,
            sigma=0.4,
            min_rupees=99,
            max_rupees=900,
            hours=((15, 23, 1.0),),
            weekday_factor=0.6,
            weekend_factor=2.5,
            festive=True,
        ),
        SpendTemplate(
            "college",
            "Education",
            (("Xerox centre", 0.5), ("Stationery shop", 0.3), ("Amazon", 0.2)),
            rate=0.1,
            median_rupees=50,
            sigma=0.7,
            max_rupees=600,
            hours=((9, 17, 1.0),),
            weekday_factor=1.2,
            weekend_factor=0.3,
        ),
        SpendTemplate(
            "pharmacy",
            "Healthcare",
            (("Apollo Pharmacy", 0.5), ("MedPlus", 0.5)),
            rate=0.02,
            median_rupees=160,
            sigma=0.5,
            min_rupees=30,
            max_rupees=900,
        ),
        SpendTemplate(
            "chores",
            "Other",
            (("Laundry", 0.6), ("Barber", 0.4)),
            rate=0.04,
            median_rupees=120,
            sigma=0.3,
            min_rupees=50,
            max_rupees=400,
            rounding="ten",
        ),
    ),
    one_offs=(
        OneOffTemplate("Headphones", "Shopping", ("Amazon", "Flipkart"), 1_200, 3_500),
        OneOffTemplate(
            "Semester books", "Education", ("Amazon", "College bookstore"), 1_500, 4_000
        ),
        OneOffTemplate("Train ticket home", "Travel", ("IRCTC",), 600, 1_800),
        OneOffTemplate("Sneakers", "Shopping", ("Myntra", "Ajio"), 1_500, 3_500),
    ),
    one_off_monthly_probability=0.3,
    zero_spend_weekday=0.08,
    zero_spend_weekend=0.15,
    payday_bump=0.5,
    month_end_squeeze=0.75,
    budget_rupees=13_000,
    category_limits_rupees={
        "Food": 4_000,
        "Transport": 1_200,
        "Shopping": 1_500,
        "Entertainment": 800,
    },
    goals=(("New phone", 25_000, 1_500),),
)

YOUNG_PROFESSIONAL = Profile(
    key="young_professional",
    label="Young professional (metro city)",
    description="₹65,000 salary, ₹18,000 rent, subscriptions, weekend and payday spikes.",
    income_name="Salary",
    income_rupees=65_000,
    payday_rules=("first", "last_working_day"),
    bills=(
        BillTemplate("rent", "Rent", 18_000, 5, "Landlord (NoBroker)"),
        BillTemplate("gym", "Gym membership", 1_500, 3, "Cult.fit"),
        BillTemplate("broadband", "Broadband", 799, 8, "ACT Fibernet"),
        BillTemplate("mobile", "Mobile postpaid", 349, 10, "Airtel"),
        BillTemplate("electricity", "Electricity", 1_400, 12, "BESCOM", sometimes_late=True),
        BillTemplate("spotify", "Spotify", 119, 15, "Spotify"),
        BillTemplate("netflix", "Netflix", 649, 20, "Netflix"),
    ),
    templates=(
        SpendTemplate(
            "coffee",
            "Food",
            (
                ("Starbucks", 0.25),
                ("Third Wave Coffee", 0.25),
                ("Chai Point", 0.3),
                ("Office cafeteria", 0.2),
            ),
            rate=0.45,
            median_rupees=140,
            sigma=0.45,
            min_rupees=20,
            max_rupees=500,
            hours=((9, 11, 0.5), (15, 18, 0.5)),
            weekday_factor=1.2,
            weekend_factor=0.5,
        ),
        SpendTemplate(
            "lunch",
            "Food",
            (
                ("Office cafeteria", 0.45),
                ("Swiggy", 0.25),
                ("Zomato", 0.2),
                ("Local restaurant", 0.1),
            ),
            rate=0.35,
            median_rupees=200,
            sigma=0.35,
            min_rupees=60,
            max_rupees=700,
            hours=((12, 15, 1.0),),
            weekday_factor=1.3,
            weekend_factor=0.3,
        ),
        SpendTemplate(
            "delivery",
            "Food",
            (("Swiggy", 0.55), ("Zomato", 0.45)),
            rate=0.17,
            median_rupees=420,
            sigma=0.4,
            min_rupees=150,
            max_rupees=1_500,
            hours=EVENING,
            weekday_factor=0.85,
            weekend_factor=1.8,
            payday_sensitivity=1.0,
            tags=("delivery",),
        ),
        SpendTemplate(
            "groceries",
            "Food",
            (("Blinkit", 0.3), ("Zepto", 0.3), ("BigBasket", 0.25), ("DMart", 0.15)),
            rate=0.15,
            median_rupees=520,
            sigma=0.6,
            min_rupees=80,
            max_rupees=3_500,
            hours=((10, 13, 0.3), (17, 22, 0.7)),
            weekend_factor=1.5,
            tags=("groceries",),
        ),
        SpendTemplate(
            "going_out",
            "Entertainment",
            (("Social", 0.25), ("Toit", 0.2), ("BookMyShow", 0.3), ("PVR INOX", 0.25)),
            rate=0.06,
            median_rupees=900,
            sigma=0.55,
            min_rupees=200,
            max_rupees=4_000,
            hours=((19, 24, 1.0),),
            weekday_factor=0.5,
            weekend_factor=3.0,
            payday_sensitivity=1.5,
            festive=True,
        ),
        SpendTemplate(
            "metro",
            "Transport",
            (("Namma Metro", 1.0),),
            rate=0.4,
            fixed_prices=(20, 30, 40, 50, 60),
            hours=((8, 10, 0.5), (18, 21, 0.5)),
            weekday_factor=1.4,
            weekend_factor=0.3,
        ),
        SpendTemplate(
            "commute",
            "Transport",
            (("Rapido", 0.35), ("Uber", 0.35), ("Ola", 0.3)),
            rate=0.28,
            median_rupees=160,
            sigma=0.4,
            min_rupees=40,
            max_rupees=600,
            hours=((8, 11, 0.5), (18, 22, 0.5)),
            weekday_factor=1.2,
            weekend_factor=0.8,
        ),
        SpendTemplate(
            "night_cab",
            "Transport",
            (("Uber", 0.5), ("Ola", 0.5)),
            rate=0.07,
            median_rupees=320,
            sigma=0.4,
            min_rupees=120,
            max_rupees=1_200,
            hours=((21, 24, 1.0),),
            weekday_factor=0.4,
            weekend_factor=2.2,
        ),
        SpendTemplate(
            "shopping",
            "Shopping",
            (("Amazon", 0.35), ("Flipkart", 0.25), ("Myntra", 0.2), ("Ajio", 0.1), ("Nykaa", 0.1)),
            rate=0.06,
            median_rupees=1_100,
            sigma=0.6,
            min_rupees=199,
            max_rupees=7_999,
            hours=((12, 24, 1.0),),
            payday_sensitivity=2.0,
            festive=True,
            rounding="retail",
        ),
        SpendTemplate(
            "health",
            "Healthcare",
            (("Apollo Pharmacy", 0.4), ("Tata 1mg", 0.3), ("Practo", 0.3)),
            rate=0.03,
            median_rupees=420,
            sigma=0.5,
            min_rupees=60,
            max_rupees=2_000,
        ),
        SpendTemplate(
            "travel",
            "Travel",
            (("IRCTC", 0.4), ("MakeMyTrip", 0.3), ("redBus", 0.3)),
            rate=0.012,
            median_rupees=1_800,
            sigma=0.5,
            min_rupees=400,
            max_rupees=8_000,
            hours=((20, 24, 1.0),),
            payday_sensitivity=1.0,
        ),
        SpendTemplate(
            "services",
            "Other",
            (("Laundry", 0.4), ("Urban Company", 0.3), ("Barber", 0.3)),
            rate=0.04,
            median_rupees=350,
            sigma=0.5,
            min_rupees=100,
            max_rupees=1_500,
            weekend_factor=1.6,
            rounding="ten",
        ),
    ),
    one_offs=(
        OneOffTemplate("New phone", "Shopping", ("Amazon", "Flipkart", "Croma"), 15_000, 35_000),
        OneOffTemplate("Flight tickets", "Travel", ("MakeMyTrip", "IndiGo"), 5_000, 14_000),
        OneOffTemplate("Furniture", "Shopping", ("IKEA", "Pepperfry"), 6_000, 18_000),
        OneOffTemplate("Laptop repair", "Other", ("Authorised service centre",), 2_500, 7_000),
    ),
    one_off_monthly_probability=0.35,
    zero_spend_weekday=0.04,
    zero_spend_weekend=0.06,
    payday_bump=0.6,
    month_end_squeeze=0.8,
    budget_rupees=45_000,
    category_limits_rupees={
        "Food": 9_000,
        "Transport": 3_500,
        "Shopping": 5_000,
        "Entertainment": 3_500,
    },
    goals=(("Emergency fund", 200_000, 10_000), ("Goa trip", 30_000, 3_000)),
)

PROFILES: dict[str, Profile] = {p.key: p for p in (STUDENT, YOUNG_PROFESSIONAL)}

# Diwali (Lakshmi Puja) dates; shopping/entertainment templates marked `festive` are boosted in
# the 12 days leading up to it.
DIWALI = {
    2024: (11, 1),
    2025: (10, 20),
    2026: (11, 8),
    2027: (10, 29),
    2028: (10, 17),
}
