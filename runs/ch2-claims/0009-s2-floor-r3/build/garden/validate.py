"""Checks on values sent by clients."""

import re
from datetime import date

from .errors import Refused

EMAIL = re.compile(r'[^@\s,;<>"]+@[^@\s,;<>"]+\.[^@\s,;<>"]+')
AMOUNT = re.compile(r"([0-9]{1,7})(?:\.([0-9]{1,2}))?")
DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
MAX_PENCE = 10_000 * 100


def text(data, field, max_length):
    """A non-blank string, returned exactly as sent."""
    value = data.get(field)
    if not isinstance(value, str) or not value.strip():
        raise Refused(f"'{field}' is required")
    if len(value) > max_length:
        raise Refused(f"'{field}' must be at most {max_length} characters")
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        raise Refused(f"'{field}' is not valid text") from None
    return value


def email(data, field="email"):
    """An email address, trimmed and lower-cased so that it can be compared."""
    value = text(data, field, 254).strip().lower()
    if not EMAIL.fullmatch(value) or not value.isprintable():
        raise Refused(f"'{field}' is not an email address")
    return value


def pence(data, field="amount"):
    value = data.get(field)
    match = AMOUNT.fullmatch(value) if isinstance(value, str) else None
    if not match:
        raise Refused(f"'{field}' must be a string of pounds such as \"12.50\"")
    total = int(match[1]) * 100 + int((match[2] or "").ljust(2, "0"))
    if not 0 < total <= MAX_PENCE:
        raise Refused(f"'{field}' must be more than 0 and no more than {MAX_PENCE // 100}")
    return total


def past_date(data, field, today):
    value = data.get(field)
    if isinstance(value, str) and DATE.fullmatch(value):
        try:
            parsed = date.fromisoformat(value)
        except ValueError:
            pass
        else:
            if parsed > today:
                raise Refused(f"'{field}' cannot be in the future")
            return value
    raise Refused(f"'{field}' must be a date such as \"2027-01-09\"")
