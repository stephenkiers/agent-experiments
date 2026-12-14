"""Checks on the values callers send us."""

import re
from datetime import date, timedelta

from .errors import Refused

MAX_PENCE = 10_000_00  # a guard against typing slips, not a spending policy
AMOUNT = re.compile(r"([0-9]{1,7})(?:\.([0-9]{1,2}))?")
DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
EMAIL = re.compile(r'[^@\s,;<>"]+@[^@\s,;<>"]+')


def text(body, field, max_length):
    """A required, non-blank string. Returned exactly as sent."""
    value = body.get(field)
    if not isinstance(value, str) or not value.strip():
        raise Refused(400, f"'{field}' is required")
    if len(value) > max_length:
        raise Refused(400, f"'{field}' must be at most {max_length} characters")
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        raise Refused(400, f"'{field}' contains invalid characters") from None
    return value


def is_email(value):
    return len(value) <= 254 and value.isprintable() and EMAIL.fullmatch(value) is not None


def email(body):
    value = text(body, "email", 300).strip()
    if not is_email(value):
        raise Refused(400, "'email' is not a valid email address")
    return value


def flag(body, field):
    value = body.get(field, False)
    if not isinstance(value, bool):
        raise Refused(400, f"'{field}' must be true or false")
    return value


def pence(body):
    value = body.get("amount")
    match = AMOUNT.fullmatch(value) if isinstance(value, str) else None
    if not match:
        raise Refused(400, "'amount' must be a string in pounds, such as \"12.50\"")
    pounds, fraction = match.groups()
    total = int(pounds) * 100 + int((fraction or "").ljust(2, "0"))
    if not 0 < total <= MAX_PENCE:
        raise Refused(400, f"'amount' must be more than 0 and at most {pounds_text(MAX_PENCE)}")
    return total


def pounds_text(total_pence):
    return f"{total_pence // 100}.{total_pence % 100:02d}"


def spent_on(body, now):
    value = body.get("spent_on")
    try:
        if not isinstance(value, str) or not DATE.fullmatch(value):
            raise ValueError
        day = date.fromisoformat(value)
    except ValueError:
        raise Refused(400, "'spent_on' must be a date such as 2027-01-09") from None
    # The hour's grace lets someone claim "today" just after midnight in British Summer Time.
    if day > (now + timedelta(hours=1)).date():
        raise Refused(400, "'spent_on' cannot be in the future")
    return value
