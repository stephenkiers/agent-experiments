"""Checks on values that arrive in request bodies."""

import re

from . import clock
from .errors import Refused

EMAIL = re.compile(r"[^@\s,;<>]+@[^@\s,;<>]+")


def text(value, field, required=True):
    """A single line of text, with stray white space removed."""
    if value is None and not required:
        return ""
    if not isinstance(value, str):
        raise Refused(400, f"{field} must be text")
    # Drop unpaired surrogates, which JSON allows but the database cannot store.
    value = " ".join(value.encode("utf-8", "ignore").decode("utf-8").split())
    if required and not value:
        raise Refused(400, f"{field} is needed")
    if len(value) > 200:
        raise Refused(400, f"{field} is too long")
    return value


def email(value):
    value = text(value, "email").lower()
    if not EMAIL.fullmatch(value):
        raise Refused(400, "that is not an email address")
    return value


def flag(value, field):
    if not isinstance(value, bool):
        raise Refused(400, f"{field} must be true or false")
    return value


def whole_number(value, field):
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= 100_000:
        raise Refused(400, f"{field} must be a whole number, 1 or more")
    return value


def future_time(value, field, now):
    try:
        seconds = clock.parse(value)
        clock.iso(seconds)
    except (AttributeError, TypeError, ValueError, OverflowError, OSError):
        raise Refused(400, f"{field} must be a time such as 2027-05-01T08:00:00Z") from None
    if seconds <= now:
        raise Refused(400, f"{field} must be in the future")
    return seconds
