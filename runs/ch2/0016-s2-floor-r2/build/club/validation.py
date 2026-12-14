"""Checks on the fields of request bodies. Each returns the cleaned value."""
import re

from .clock import parse_time
from .errors import Refused

EMAIL = re.compile(r"[^@\s,;<>\"]+@[^@\s,;<>\"]+")


def text(data, field, required=True, limit=200):
    value = data.get(field, None if required else "")
    if not isinstance(value, str):
        raise Refused(400, f"'{field}' must be a string")
    value = value.strip()
    if required and not value:
        raise Refused(400, f"'{field}' must not be empty")
    # isprintable() rejects newlines, which would corrupt email subjects, and
    # unpaired surrogates, which cannot be stored.
    if len(value) > limit or not value.isprintable():
        raise Refused(400, f"'{field}' must be one line of at most {limit} characters")
    return value


def email(data):
    value = text(data, "email", limit=254).lower()
    if not EMAIL.fullmatch(value):
        raise Refused(400, "'email' is not an email address")
    return value


def boolean(data, field, default):
    value = data.get(field, default)
    if not isinstance(value, bool):
        raise Refused(400, f"'{field}' must be true or false")
    return value


def places(data):
    value = data.get("places")
    # bool is a subclass of int, so check the exact type.
    if type(value) is not int or not 1 <= value <= 10000:
        raise Refused(400, "'places' must be a whole number from 1 to 10000")
    return value


def future_time(data, field, now):
    try:
        value = parse_time(data.get(field))
    except ValueError:
        raise Refused(400, f"'{field}' must be a time like 2027-05-01T08:00:00Z") from None
    if value <= now:
        raise Refused(400, f"'{field}' must be in the future")
    return value
