"""Suggest a category from a shop name or description (before the user's own rules exist).

The same words the app uses for pictures (mobile/src/lib/visuals.ts), mapped to the system
categories. The user's confirmed choices ("merchant rules") always win over these guesses.
"""

import re

# Order matters: the first match wins (gaming café before café, metro before generic words).
KEYWORDS: list[tuple[str, str]] = [
    (r"steam|gaming|playstation|xbox", "Entertainment"),
    (r"\b(chai|tea|chaayos)\b|coffee|starbucks|third wave|blue tokai|\bcafe\b|café", "Food"),
    (r"dhaba|canteen|\bmess\b|cafeteria|tiffin|swiggy|zomato|food|haldiram|sweet|mithai", "Food"),
    (r"bakery|pizza|domino|burger|mcdonald|kfc|restaurant|biryani|dine|thali|lunch|dinner", "Food"),
    (r"breakfast|snack|maggi|samosa|dosa|idli|juice|eatery", "Food"),
    (r"blinkit|zepto|bigbasket|big basket|dmart|kirana|grocer|instamart|jiomart|milk", "Food"),
    (r"\b(toit|pub|bar|brewery|beer)\b", "Entertainment"),
    (
        r"metro|rapido|bike taxi|\b(auto|rickshaw|uber|ola|cab|taxi)\b|redbus|\bbus\b|bmtc",
        "Transport",
    ),
    (r"ksrtc|petrol|diesel|fuel|indian oil|bharat petroleum|parking|fastag|toll", "Transport"),
    (
        r"irctc|train|railway|indigo|air india|akasa|vistara|flight|makemytrip|goibibo|hotel",
        "Travel",
    ),
    (r"oyo|airbnb|trip", "Travel"),
    (
        r"netflix|prime video|hotstar|disney|jiocinema|youtube premium|spotify|gaana",
        "Bills & subscriptions",
    ),
    (
        r"\brent\b|\bpg\b|nobroker|landlord|hostel|bescom|electricity|power bill|fibernet",
        "Bills & subscriptions",
    ),
    (r"broadband|wi-?fi|airtel|\bjio\b|\bvi\b|recharge|postpaid|prepaid", "Bills & subscriptions"),
    (r"bookmyshow|pvr|inox|cinema|movie|concert|cult\.?fit|\bgym\b|fitness", "Entertainment"),
    (r"pharmacy|apollo|medplus|1mg|chemist|medic|practo|doctor|clinic|hospital", "Healthcare"),
    (r"xerox|print|stationery|book|course|udemy|coursera|fees|tuition|exam", "Education"),
    (r"myntra|ajio|fashion|clothes|nykaa|beauty|amazon|flipkart|meesho|croma", "Shopping"),
    (r"reliance digital|electronics|laptop|ikea|pepperfry|furniture|decathlon|shoes", "Shopping"),
    (r"laundry|dry ?clean|barber|salon|haircut|urban company", "Other"),
]
_COMPILED = [(re.compile(p, re.IGNORECASE), c) for p, c in KEYWORDS]


def guess_category(*texts: str | None) -> str | None:
    """System category name for the first text that matches, or None."""
    for text in texts:
        if not text:
            continue
        for pattern, category in _COMPILED:
            if pattern.search(text):
                return category
    return None


def merchant_key(merchant: str) -> str:
    """How a shop is remembered: lowercase, single spaces, no punctuation at the ends."""
    return re.sub(r"\s+", " ", merchant).strip(" .,-*:/").lower()
