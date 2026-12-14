"""Turns what a caller sent into checked values. Money is whole pence throughout."""
import re
from datetime import date

from .errors import invalid

_MONEY = re.compile(r"\s*(?:£\s*)?([0-9]{1,9})(?:\.([0-9]{1,2}))?\s*")
_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
_EMAIL = re.compile(r"[^\s@<>,;\x00-\x1f\x7f]+@[^\s@<>,;\x00-\x1f\x7f]+")
MAX_TEXT = 2000


def pounds(pence):
    return f"{pence // 100}.{pence % 100:02d}"


def money(value, field, *, allow_zero=False):
    match = _MONEY.fullmatch(value) if isinstance(value, str) else None
    if not match:
        raise invalid("Enter an amount in pounds, such as 12.50, without commas.", field)
    pence = int(match[1]) * 100 + int((match[2] or "").ljust(2, "0"))
    if pence == 0 and not allow_zero:
        raise invalid("The amount must be more than zero.", field)
    return pence


def optional_text(value, field):
    """Text, or None if nothing (or only spaces) was sent."""
    if value is None:
        return None
    if not isinstance(value, str):
        raise invalid(f"The {field} must be text.", field)
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        raise invalid(f"The {field} contains characters that cannot be saved.", field)
    if len(value) > MAX_TEXT:
        raise invalid(f"The {field} is too long (the limit is {MAX_TEXT} characters).", field)
    return value if value.strip() else None


def text(value, field, missing):
    result = optional_text(value, field)
    if result is None:
        raise invalid(missing, field)
    return result


def day(value, field):
    if isinstance(value, str) and _DATE.fullmatch(value):
        try:
            return date.fromisoformat(value)
        except ValueError:
            pass
    raise invalid("Enter a real date, written like 2027-01-09.", field)


def email(value, field="email"):
    cleaned = value.strip() if isinstance(value, str) else ""
    if len(cleaned) > 254 or not _EMAIL.fullmatch(cleaned) or optional_text(cleaned, field) is None:
        raise invalid("Enter one email address, such as sam@example.org.", field)
    return cleaned


def flag(value, field):
    if not isinstance(value, bool):
        raise invalid(f"{field} must be true or false.", field)
    return value
