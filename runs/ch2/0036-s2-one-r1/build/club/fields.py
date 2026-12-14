"""Checking what callers send."""

import re

from . import clock
from .errors import Refused

EMAIL = re.compile(r"[^@\s,;<>]+@[^@\s,;<>]+")


def _bad(message):
    return Refused(message, 400)


def text(data, key, limit=200, required=True):
    value = data.get(key)
    if value is None and not required:
        return ""
    if not isinstance(value, str):
        raise _bad(f"'{key}' must be text.")
    value = " ".join(value.split())  # also keeps line breaks out of email subjects
    if required and not value:
        raise _bad(f"'{key}' is required.")
    if len(value) > limit:
        raise _bad(f"'{key}' is too long.")
    return value


def email(data, key="email"):
    value = text(data, key, limit=254)
    if not EMAIL.fullmatch(value):
        raise _bad(f"'{key}' must be one email address.")
    return value


def whole_number(value, key, lowest=1, highest=10**9):
    if type(value) is not int or not lowest <= value <= highest:
        raise _bad(f"'{key}' must be a whole number from {lowest} to {highest}.")
    return value


def flag(data, key):
    value = data.get(key, False)
    if not isinstance(value, bool):
        raise _bad(f"'{key}' must be true or false.")
    return value


def future_time(unit, data, key):
    try:
        moment = clock.parse(text(data, key))
    except (ValueError, OverflowError):
        raise _bad(f"'{key}' must be a time like 2027-05-01T08:00:00Z.") from None
    if moment <= unit.now:
        raise _bad(f"'{key}' must be in the future.")
    if moment.year > 9000:
        raise _bad(f"'{key}' is too far in the future.")
    return clock.stamp(moment)
