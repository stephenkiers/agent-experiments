"""Checks on values that arrive in request bodies."""

import re
import unicodedata

from . import clock
from .errors import Refused

MAX_PLACES = 10_000
_EMAIL = re.compile(r"[^@\s,;<>\"]+@[^@\s,;<>\"]+")


def text(body, field, max_length=200, required=True):
    """A one-line string. Line breaks are refused as they could forge mail headers."""
    value = body.get(field, None if required else "")
    if not isinstance(value, str):
        raise Refused(400, f"'{field}' must be a string")
    value = value.strip()
    if required and not value:
        raise Refused(400, f"'{field}' must not be empty")
    if len(value) > max_length:
        raise Refused(400, f"'{field}' is too long")
    if any(unicodedata.category(c) in ("Cc", "Cs", "Zl", "Zp") for c in value):
        raise Refused(400, f"'{field}' contains characters that are not allowed")
    return value


def email(body, field="email"):
    value = text(body, field, max_length=254)
    if not _EMAIL.fullmatch(value):
        raise Refused(400, f"'{field}' is not an email address")
    return value


def flag(body, field):
    value = body.get(field, False)
    if not isinstance(value, bool):
        raise Refused(400, f"'{field}' must be true or false")
    return value


def places(body):
    value = body.get("places")
    # bool is a subclass of int, so check the exact type.
    if type(value) is not int or not 1 <= value <= MAX_PLACES:
        raise Refused(400, f"'places' must be a whole number from 1 to {MAX_PLACES}")
    return value


def future_time(body, field, now):
    try:
        value = clock.parse(text(body, field))
        clock.iso(value)
    except (ValueError, OverflowError):
        raise Refused(400, f"'{field}' must be a time such as 2027-05-01T08:00:00Z")
    if value <= now:
        raise Refused(400, f"'{field}' must be in the future")
    return value
