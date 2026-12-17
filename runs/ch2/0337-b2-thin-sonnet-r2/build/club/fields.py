"""Checking the values that arrive in request bodies."""
import re

from . import clock
from .errors import Refused

EMAIL = re.compile(r"[^@\s,;<>]+@[^@\s,;<>]+")


def text(body, key, limit=200, required=True):
    value = body.get(key)
    if value is None and not required:
        return ""
    if not isinstance(value, str):
        raise Refused(400, f"'{key}' must be text.")
    value = " ".join(value.split())  # no line breaks in names or subject lines
    if len(value) > limit or (required and not value):
        raise Refused(400, f"'{key}' must be 1 to {limit} characters.")
    return value


def email(body, key="email"):
    value = text(body, key, limit=254).lower()
    if not EMAIL.fullmatch(value):
        raise Refused(400, f"'{key}' is not an email address.")
    return value


def flag(body, key):
    value = body.get(key, False)
    if not isinstance(value, bool):
        raise Refused(400, f"'{key}' must be true or false.")
    return value


def whole_number(value, key):
    if type(value) is not int or not 1 <= value <= 1_000_000_000:
        raise Refused(400, f"'{key}' must be a whole number, 1 or more.")
    return value


def future_time(body, key, now):
    try:
        value = clock.parse(body.get(key))
    except (AttributeError, TypeError, ValueError, OverflowError):
        raise Refused(400, f"'{key}' must be a time like 2027-05-01T08:00:00Z.") from None
    if not now < value or value.year > 9000:
        raise Refused(400, f"'{key}' must be in the future.")
    return clock.iso(value)


def guest(body):
    """The guest's name, or None if the body asks for no guest."""
    if body.get("guest_name") in (None, ""):
        return None
    return text(body, "guest_name", limit=100, required=False) or None
