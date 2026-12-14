"""Checks on what callers send us."""
import re

from . import clock
from .errors import Refused

EMAIL = re.compile(r"[^@\s,;<>\"]+@[^@\s,;<>\"]+")


def text(value, field, limit=200, required=True):
    """A single line of text, trimmed."""
    if value is None and not required:
        return ""
    if not isinstance(value, str):
        raise Refused(400, f"{field} must be text")
    value = value.strip()
    if required and not value:
        raise Refused(400, f"{field} is required")
    if len(value) > limit or not value.isprintable():
        raise Refused(400, f"{field} must be one line of at most {limit} characters")
    return value


def description(value):
    if not isinstance(value, str) or len(value) > 5000:
        raise Refused(400, "description must be text of at most 5000 characters")
    try:
        value.encode("utf-8")  # JSON can carry half a character; SQLite can't
    except UnicodeEncodeError:
        raise Refused(400, "description contains an invalid character") from None
    return value.strip()


def email(value):
    value = text(value, "email", limit=254)
    if not EMAIL.fullmatch(value):
        raise Refused(400, "that is not an email address")
    return value


def flag(value, field):
    if not isinstance(value, bool):
        raise Refused(400, f"{field} must be true or false")
    return value


def whole_number(value, field):
    if type(value) is not int or not 1 <= value <= 100_000:
        raise Refused(400, f"{field} must be a whole number, 1 or more")
    return value


def future_time(value, field, now):
    try:
        seconds = clock.parse(value)
    except (ValueError, OverflowError):
        raise Refused(400, f"{field} must be a time like 2027-05-01T08:00:00Z") from None
    if seconds <= now:
        raise Refused(400, f"{field} must be in the future")
    return seconds
