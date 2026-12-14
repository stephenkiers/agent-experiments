"""Checks on what clients send."""

import re
import unicodedata

from .clock import parse_time
from .errors import Refused

EMAIL = re.compile(r"[^@\s,;<>\"]+@[^@\s,;<>\"]+")


def text(body, field, limit=200, required=True):
    value = body.get(field, "")
    if not isinstance(value, str):
        raise Refused(400, f"{field} must be text")
    value = value.strip()
    # Cc: control characters, including newlines. Cs: broken unicode.
    if any(unicodedata.category(c) in ("Cc", "Cs") for c in value):
        raise Refused(400, f"{field} contains characters that are not allowed")
    if required and not value:
        raise Refused(400, f"{field} is required")
    if len(value) > limit:
        raise Refused(400, f"{field} is too long")
    return value


def email(body):
    value = text(body, "email", limit=254).lower()
    if not EMAIL.fullmatch(value):
        raise Refused(400, "email is not an email address")
    return value


def boolean(body, field, default):
    value = body.get(field, default)
    if not isinstance(value, bool):
        raise Refused(400, f"{field} must be true or false")
    return value


def places(body):
    value = body.get("places")
    # bool is a kind of int in Python, so rule it out by name.
    if not isinstance(value, int) or isinstance(value, bool) or not 1 <= value <= 10_000:
        raise Refused(400, "places must be a whole number from 1 to 10000")
    return value


def future_time(body, field, now):
    try:
        value = parse_time(text(body, field, limit=40))
    except ValueError:
        raise Refused(400, f"{field} must be a time like 2027-05-01T08:00:00Z") from None
    if value <= now:
        raise Refused(400, f"{field} must be in the future")
    return value
