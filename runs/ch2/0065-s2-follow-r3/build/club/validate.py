"""Checks on values that arrive from outside."""

import re
import unicodedata

from .clock import parse_time
from .errors import Refused

EMAIL = re.compile(r"[^@\s,;<>\"]+@[^@\s,;<>\"]+")
LARGEST_ID = 2**62


def text(value, field, max_length=200, required=True):
    if value is None and not required:
        return ""
    if not isinstance(value, str):
        raise Refused(400, f"{field} must be text")
    value = value.strip()
    # Category C covers line breaks, other control characters and lone surrogates.
    if any(unicodedata.category(ch) in ("Cc", "Cs") for ch in value):
        raise Refused(400, f"{field} contains characters that are not allowed")
    if required and not value:
        raise Refused(400, f"{field} is required")
    if len(value) > max_length:
        raise Refused(400, f"{field} is too long")
    return value


def email(value):
    value = text(value, "email", 254).lower()
    if not EMAIL.fullmatch(value):
        raise Refused(400, "email is not a valid address")
    return value


def flag(value, field):
    if not isinstance(value, bool):
        raise Refused(400, f"{field} must be true or false")
    return value


def integer(value, field, minimum=1, maximum=LARGEST_ID):
    if type(value) is not int or not minimum <= value <= maximum:
        raise Refused(400, f"{field} must be a whole number from {minimum} to {maximum}")
    return value


def places(value):
    return integer(value, "places", 1, 10000)


def future_time(value, field, now):
    try:
        moment = parse_time(value)
    except (AttributeError, TypeError, ValueError, OverflowError):
        raise Refused(400, f"{field} must be a time such as 2027-05-01T08:00:00Z") from None
    if moment <= now:
        raise Refused(400, f"{field} must be in the future")
    return moment
