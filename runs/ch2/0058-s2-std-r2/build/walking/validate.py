"""Checks on untrusted input. Every function raises `Refused(Reason.INVALID)` on bad input."""

import re
from datetime import UTC, datetime

from walking.domain import Reason, Refused

_EMAIL = re.compile(r"[^@\s,;<>\"]+@[^@\s,;<>\"]+")
_PHONE = re.compile(r"[0-9+() .-]{3,40}")


def invalid(message: str) -> Refused:
    """Build the refusal for bad input. Cannot fail."""
    return Refused(Reason.INVALID, message)


def text(value: object, field: str, longest: int) -> str:
    """A non-blank, printable string of at most `longest` characters, trimmed."""
    if not isinstance(value, str):
        raise invalid(f"{field} must be a string")
    trimmed = value.strip()
    if not trimmed or len(trimmed) > longest or not trimmed.isprintable():
        raise invalid(f"{field} must be 1 to {longest} printable characters")
    return trimmed


def email(value: object, field: str = "email") -> str:
    """An email address, lower-cased so that one person has one spelling."""
    address = text(value, field, 254).lower()
    if not _EMAIL.fullmatch(address):
        raise invalid(f"{field} is not an email address")
    return address


def phone(value: object) -> str:
    """A phone number: digits, spaces and + ( ) . - only."""
    number = text(value, "phone", 40)
    if not _PHONE.fullmatch(number):
        raise invalid("phone is not a phone number")
    return number


def whole_number(value: object, field: str, lowest: int, highest: int) -> int:
    """An integer (not a boolean) within the inclusive range."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise invalid(f"{field} must be a whole number")
    if not lowest <= value <= highest:
        raise invalid(f"{field} must be between {lowest} and {highest}")
    return value


def flag(value: object, field: str) -> bool:
    """A JSON true or false."""
    if not isinstance(value, bool):
        raise invalid(f"{field} must be true or false")
    return value


def instant(value: object, field: str) -> datetime:
    """An ISO 8601 time with a UTC offset, in years 2000 to 2999, to the whole second."""
    raw = text(value, field, 40)
    try:
        parsed = datetime.fromisoformat(raw)
    except ValueError as error:
        raise invalid(f"{field} must be an ISO 8601 time") from error
    if parsed.tzinfo is None:
        raise invalid(f"{field} must say its time zone, such as a final Z")
    if not 2000 <= parsed.year <= 2999:
        raise invalid(f"{field} is out of range")
    return parsed.astimezone(UTC).replace(microsecond=0)
