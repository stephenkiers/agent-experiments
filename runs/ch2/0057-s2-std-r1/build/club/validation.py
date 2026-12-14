"""Checks for type, format and length of everything that comes from outside."""

import re
from datetime import UTC, datetime, timedelta

from club.errors import Invalid

MAX_EMAIL = 254
MAX_NAME = 100
MAX_TITLE = 200
MAX_PLACES = 1000
MAX_ID = 10**12

_EMAIL = re.compile(r"[A-Za-z0-9._%+'-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+")
_PHONE = re.compile(r"[0-9 +()-]{3,30}")


def email(value: object, field: str) -> str:
    """Return the address in lower case. Raises Invalid if it is not an email address."""
    if not isinstance(value, str) or len(value) > MAX_EMAIL or not _EMAIL.fullmatch(value):
        raise Invalid(f"{field} must be an email address")
    return value.lower()


def text(value: object, field: str, max_length: int) -> str:
    """Return trimmed single-line text. Raises Invalid if empty, too long or not printable."""
    if isinstance(value, str):
        trimmed = value.strip()
        if 0 < len(trimmed) <= max_length and trimmed.isprintable():
            return trimmed
    raise Invalid(f"{field} must be 1 to {max_length} printable characters on one line")


def phone(value: object) -> str:
    """Raises Invalid unless the value looks like a phone number."""
    if not isinstance(value, str) or not _PHONE.fullmatch(value):
        raise Invalid("phone must be 3 to 30 digits, spaces or + ( ) -")
    return value


def whole_number(value: object, field: str, lowest: int, highest: int) -> int:
    """Raises Invalid unless the value is an integer (not a boolean) in range."""
    if not isinstance(value, int) or isinstance(value, bool) or not lowest <= value <= highest:
        raise Invalid(f"{field} must be a whole number from {lowest} to {highest}")
    return value


def flag(value: object, field: str) -> bool:
    """Raises Invalid unless the value is true or false."""
    if not isinstance(value, bool):
        raise Invalid(f"{field} must be true or false")
    return value


def utc_time(value: object, field: str) -> datetime:
    """Parse an ISO 8601 UTC time, to whole seconds. Raises Invalid otherwise."""
    message = f"{field} must be an ISO 8601 time in UTC, like 2027-05-01T08:00:00Z"
    if not isinstance(value, str) or len(value) > 40:
        raise Invalid(message)
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError as error:
        raise Invalid(message) from error
    if parsed.utcoffset() != timedelta(0) or not 2000 <= parsed.year <= 9000:
        raise Invalid(message)
    return parsed.astimezone(UTC).replace(microsecond=0)
