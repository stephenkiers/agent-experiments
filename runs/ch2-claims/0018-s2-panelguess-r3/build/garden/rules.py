"""Reading and checking what people send. Nothing here touches the database."""
import re
from datetime import date

from .errors import Refused

# A leading £ and surrounding spaces are fine; commas and a third decimal are not.
MONEY = re.compile(r"\s*(?:£\s*)?([0-9]{1,9})(?:\.([0-9]{1,2}))?\s*")
DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
EMAIL = re.compile(r"[^@\s,;<>\x00-\x1f\x7f]+@[^@\s,;<>\x00-\x1f\x7f]+")


def pence(value, field):
    """'£12.5' -> 1250. Zero is allowed here; callers decide whether it makes sense."""
    match = MONEY.fullmatch(value) if isinstance(value, str) else None
    if not match:
        raise Refused(400, f'{field} must be pounds written like "12.50"')
    pounds, fraction = match.groups()
    return int(pounds) * 100 + int((fraction or "").ljust(2, "0"))


def pounds(amount):
    return f"{amount // 100}.{amount % 100:02d}"


def a_date(value, field):
    if isinstance(value, str) and DATE.fullmatch(value):
        try:
            return date.fromisoformat(value)
        except ValueError:
            pass
    raise Refused(400, f'{field} must be a date written like "2027-01-09"')


def text(value, field, limit, one_line=False):
    """A required piece of text, returned exactly as sent."""
    if not isinstance(value, str) or not value.strip():
        raise Refused(400, f"{field} is required")
    if len(value) > limit:
        raise Refused(400, f"{field} must be {limit} characters or fewer")
    if one_line and not value.isprintable():
        raise Refused(400, f"{field} must be a single line of plain text")
    return value


def email(value):
    value = value.strip() if isinstance(value, str) else ""
    if len(value) > 254 or not EMAIL.fullmatch(value):
        raise Refused(400, "a valid email address is required")
    return value


def flag(body, field):
    value = body.get(field, False)
    if not isinstance(value, bool):
        raise Refused(400, f"{field} must be true or false")
    return value


def same_description(first, second):
    """Capitals and spacing do not make two descriptions different."""
    return " ".join(first.split()).casefold() == " ".join(second.split()).casefold()
