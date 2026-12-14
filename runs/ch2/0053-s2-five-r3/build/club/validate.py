"""Checks on what arrives in request bodies."""

from . import clock
from .errors import Refused


def text(value, field, limit=200, required=True):
    """A single line of text, trimmed."""
    if not isinstance(value, str):
        raise Refused(400, f"{field} must be text")
    value = value.strip()
    if required and not value:
        raise Refused(400, f"{field} is required")
    if len(value) > limit or not all(c.isprintable() for c in value):
        raise Refused(400, f"{field} must be one line of at most {limit} characters")
    return value


def whole_number(value, field, low=1, high=10_000):
    if type(value) is not int or not low <= value <= high:
        raise Refused(400, f"{field} must be a whole number from {low} to {high}")
    return value


def boolean(value, field):
    if not isinstance(value, bool):
        raise Refused(400, f"{field} must be true or false")
    return value


def future_time(value, field, now):
    try:
        moment = clock.parse(value)
    except (AttributeError, ValueError, OverflowError):
        raise Refused(400, f"{field} must be a time like 2027-05-01T08:00:00Z") from None
    if moment <= now:
        raise Refused(400, f"{field} must be in the future")
    return clock.stamp(moment)


def email_key(address):
    """Addresses are compared ignoring case and spaces."""
    return "".join(address.split()).lower()


def email(value):
    address = "".join(text(value, "email", 254).split())
    local, _, domain = address.rpartition("@")
    if not local or not domain or "@" in local or any(c in address for c in ",;<>"):
        raise Refused(400, "email must be a single email address")
    return address


def only_fields(body, allowed):
    unknown = set(body) - set(allowed)
    if unknown:
        raise Refused(400, f"These can't be changed: {', '.join(sorted(unknown))}")
    if not body:
        raise Refused(400, "Nothing to change")
