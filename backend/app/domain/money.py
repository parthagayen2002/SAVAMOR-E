"""Money is integer paise everywhere. These helpers only format for humans and files."""


def paise_to_rupees_str(paise: int) -> str:
    """Machine-readable rupees with exactly two decimals: 12345 → '123.45'."""
    sign = "-" if paise < 0 else ""
    rupees, rem = divmod(abs(paise), 100)
    return f"{sign}{rupees}.{rem:02d}"


def format_inr(paise: int) -> str:
    """Indian digit grouping: 12345678900 → '₹12,34,56,789.00'."""
    sign = "-" if paise < 0 else ""
    rupees, rem = divmod(abs(paise), 100)
    digits = str(rupees)
    if len(digits) > 3:
        head, tail = digits[:-3], digits[-3:]
        groups = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        digits = ",".join(groups) + "," + tail
    return f"{sign}₹{digits}.{rem:02d}"


def format_rupees(paise: int) -> str:
    """Whole rupees for estimates, rounded half up: 435_049 → '₹4,350'."""
    rounded = (abs(paise) + 50) // 100 * 100
    return format_inr(-rounded if paise < 0 else rounded)[:-3]
