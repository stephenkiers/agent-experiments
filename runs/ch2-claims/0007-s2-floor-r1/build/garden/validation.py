"""Checks on what callers send."""

import re
from datetime import date

from .errors import Refused

MAX_PENCE = 100_000_00  # £100,000: far above any real claim, so catches slips


def text(data: dict, field: str, limit: int) -> str:
    """A required, non-blank string, returned exactly as sent."""
    value = data.get(field)
    if not isinstance(value, str) or not value.strip():
        raise Refused(400, f"'{field}' is required")
    if len(value) > limit:
        raise Refused(400, f"'{field}' must be at most {limit} characters")
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        raise Refused(400, f"'{field}' is not valid text")
    return value


def is_email(value: str) -> bool:
    return len(value) <= 254 and bool(re.fullmatch(r"[^@\s,;<>]+@[^@\s,;<>]+", value)) and value.isprintable()


def email(data: dict) -> str:
    value = text(data, "email", 300).strip()
    if not is_email(value):
        raise Refused(400, "'email' is not an email address")
    return value


def pence(data: dict) -> int:
    value = data.get("amount")
    match = isinstance(value, str) and re.fullmatch(r"([0-9]{1,9})(?:\.([0-9]{1,2}))?", value)
    if not match:
        raise Refused(400, "'amount' must be a string in pounds, such as \"12.50\"")
    pounds, fraction = match.groups()
    total = int(pounds) * 100 + int((fraction or "").ljust(2, "0"))
    if not 0 < total <= MAX_PENCE:
        raise Refused(400, f"'amount' must be more than 0 and at most {pounds_string(MAX_PENCE)}")
    return total


def pounds_string(total: int) -> str:
    return f"{total // 100}.{total % 100:02d}"


def spent_on(data: dict, today: date) -> str:
    value = data.get("spent_on")
    try:
        if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
            raise ValueError
        day = date.fromisoformat(value)
    except (TypeError, ValueError):
        raise Refused(400, "'spent_on' must be a date such as \"2027-01-09\"")
    if day > today:
        raise Refused(400, "'spent_on' cannot be in the future")
    return value
