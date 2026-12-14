"""Money is held as a whole number of pence, never as a float."""
import re

from .errors import invalid

_AMOUNT = re.compile(r"(-?)£?\s*([0-9]{1,9})(?:\.([0-9]{1,2}))?")


def parse_money(value, field):
    """Read an amount as people write it: "£12.5", "7", " 3.20 ".

    Anything that would need rounding or guessing is refused. A minus sign is
    understood so that the caller can say "more than zero" rather than "not an
    amount".
    """
    match = _AMOUNT.fullmatch(value.strip()) if isinstance(value, str) else None
    if not match:
        raise invalid(field, 'Write the amount in pounds and pence, for example "12.50".')
    sign, pounds, pence = match.groups()
    total = int(pounds) * 100 + int((pence or "").ljust(2, "0"))
    return -total if sign else total


def format_money(pence):
    """Pence as "12.50"."""
    return f"{pence // 100}.{pence % 100:02d}"


def pounds(pence):
    """Pence as "£12.50", for mail and messages."""
    return "£" + format_money(pence)
