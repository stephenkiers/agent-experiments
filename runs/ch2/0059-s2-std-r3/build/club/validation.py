"""Checks on values that come from outside. Every function raises Refused(INVALID)."""

import re
import unicodedata
from datetime import UTC, datetime

from club.errors import Refusal, Refused

MAX_EMAIL = 254
MAX_NAME = 100
MAX_TITLE = 200
MAX_PLACES = 500
MAX_CONTACTS = 20
MAX_ID = 2**53

_EMAIL = re.compile(r"[^@\s<>,;\"]+@[^@\s<>,;\"]+\.[^@\s<>,;\"]+")
_PHONE = re.compile(r"[0-9+() .\-]{3,30}")


def invalid(message: str) -> Refused:
    return Refused(Refusal.INVALID, message)


def text(value: object, field: str, max_length: int) -> str:
    """A non-blank single line, trimmed."""
    if not isinstance(value, str):
        raise invalid(f"{field} must be a string")
    trimmed = value.strip()
    if not 1 <= len(trimmed) <= max_length:
        raise invalid(f"{field} must be 1 to {max_length} characters")
    if any(unicodedata.category(c) in ("Cc", "Cs", "Zl", "Zp") for c in trimmed):
        raise invalid(f"{field} must not contain control characters")
    return trimmed


def email(value: object, field: str = "email") -> str:
    """An email address, lower-cased so one person has one spelling."""
    address = text(value, field, MAX_EMAIL).lower()
    if not _EMAIL.fullmatch(address):
        raise invalid(f"{field} is not an email address")
    return address


def phone(value: object) -> str:
    number = text(value, "phone", 30)
    if not _PHONE.fullmatch(number):
        raise invalid("phone is not a phone number")
    return number


def integer(value: object, field: str, lowest: int, highest: int) -> int:
    if not isinstance(value, int) or isinstance(value, bool):
        raise invalid(f"{field} must be a whole number")
    if not lowest <= value <= highest:
        raise invalid(f"{field} must be from {lowest} to {highest}")
    return value


def boolean(value: object, field: str) -> bool:
    if not isinstance(value, bool):
        raise invalid(f"{field} must be true or false")
    return value


def utc_time(value: object, field: str) -> datetime:
    """An ISO 8601 time with a zone, returned in UTC to the whole second."""
    raw = text(value, field, 40)
    try:
        moment = datetime.fromisoformat(raw)
        if moment.tzinfo is None:
            raise invalid(f"{field} must say its time zone, e.g. end in Z")
        moment = moment.astimezone(UTC)
    except (ValueError, OverflowError) as error:
        raise invalid(f"{field} is not an ISO 8601 time") from error
    if not 2000 <= moment.year <= 2200:
        raise invalid(f"{field} is out of range")
    return moment.replace(microsecond=0)
