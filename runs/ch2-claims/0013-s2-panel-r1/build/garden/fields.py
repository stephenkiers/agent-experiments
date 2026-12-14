"""Checking and converting the values that arrive in request bodies."""

import re
from datetime import date

from .errors import Refused

MONEY = re.compile(r"([0-9]{1,7})(?:\.([0-9]{1,2}))?")
DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
EMAIL = re.compile(r"[^@\s,;<>\x00-\x1f\x7f]+@[^@\s,;<>\x00-\x1f\x7f]+")


def text(value, name, limit=500):
    """A required, non-blank string, returned exactly as sent."""
    if not isinstance(value, str) or not value.strip():
        raise Refused(400, f"{name} is required")
    if len(value) > limit:
        raise Refused(400, f"{name} must be at most {limit} characters")
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        raise Refused(400, f"{name} is not valid text") from None
    if "\x00" in value:
        raise Refused(400, f"{name} is not valid text")
    return value


def email(value):
    address = text(value, "email", 254).strip()
    if not EMAIL.fullmatch(address):
        raise Refused(400, "email is not an email address")
    return address


def flag(value, name):
    if not isinstance(value, bool):
        raise Refused(400, f"{name} must be true or false")
    return value


def pence(value, name):
    """Pounds sent as a string, such as "12.50", to a whole number of pence."""
    match = MONEY.fullmatch(value) if isinstance(value, str) else None
    if not match:
        raise Refused(400, f'{name} must be pounds as a string, such as "12.50"')
    pounds, part = match.groups()
    return int(pounds) * 100 + int((part or "").ljust(2, "0"))


def pounds(amount_in_pence):
    return f"{amount_in_pence // 100}.{amount_in_pence % 100:02d}"


def day(value, name):
    if isinstance(value, str) and DATE.fullmatch(value):
        try:
            return date.fromisoformat(value)
        except ValueError:
            pass
    raise Refused(400, f"{name} must be a date such as 2027-01-09")
