"""Checks on values arriving in request bodies."""

from . import clock
from .errors import Refused


def text(value, field, required=True, limit=200):
    if value is None and not required:
        return ""
    if not isinstance(value, str) or len(value.strip()) > limit:
        raise Refused(400, f"'{field}' must be text of at most {limit} characters.")
    value = value.strip()
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        raise Refused(400, f"'{field}' contains characters that cannot be stored.")
    if required and not value:
        raise Refused(400, f"'{field}' is required.")
    return value


def email(value):
    value = text(value, "email").lower()
    local, _, domain = value.partition("@")
    if not local or not domain or "@" in domain or any(c.isspace() for c in value):
        raise Refused(400, "That is not an email address.")
    return value


def flag(value, field):
    if not isinstance(value, bool):
        raise Refused(400, f"'{field}' must be true or false.")
    return value


def places(value):
    if type(value) is not int or not 1 <= value <= 10000:
        raise Refused(400, "'places' must be a whole number, 1 or more.")
    return value


def future_time(value, now):
    try:
        parsed = clock.parse(value)
    except (ValueError, OverflowError):
        raise Refused(400, "'starts_at' must be a time like 2027-05-01T08:00:00Z.")
    if not now < parsed or parsed.year > 9000:
        raise Refused(400, "'starts_at' must be in the future.")
    return clock.stamp(parsed)
