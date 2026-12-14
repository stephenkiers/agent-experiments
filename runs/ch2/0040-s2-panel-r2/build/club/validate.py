"""Checks on values that arrive in request bodies."""

from . import clock
from .errors import Refused


def text(data, field, required=True, limit=200):
    """A single line of text with tidy spacing."""
    value = data.get(field, "")
    if not isinstance(value, str):
        raise Refused(400, f"{field} must be text")
    value = " ".join(value.split())
    if required and not value:
        raise Refused(400, f"{field} is required")
    if len(value) > limit:
        raise Refused(400, f"{field} is too long")
    return value


def paragraph(data, field, limit=2000):
    value = data.get(field, "")
    if not isinstance(value, str) or len(value) > limit:
        raise Refused(400, f"{field} must be text of at most {limit} characters")
    return value.strip()


def address(value):
    """An email address as we store it: without any spaces."""
    if not isinstance(value, str):
        raise Refused(400, "email is required")
    value = "".join(value.split())
    local, _, domain = value.rpartition("@")
    if not local or not domain or len(value) > 254 or not value.isprintable():
        raise Refused(400, "that is not an email address")
    return value


def flag(data, field, default=False):
    value = data.get(field, default)
    if not isinstance(value, bool):
        raise Refused(400, f"{field} must be true or false")
    return value


def number(data, field, low, high):
    value = data.get(field)
    if type(value) is not int or not low <= value <= high:
        raise Refused(400, f"{field} must be a whole number from {low} to {high}")
    return value


def future_time(data, field, now):
    try:
        value = clock.parse(data.get(field))
    except (ValueError, TypeError, AttributeError, OverflowError):
        raise Refused(400, f"{field} must be a time like 2027-05-01T08:00:00Z") from None
    if value <= now:
        raise Refused(400, f"{field} must be in the future")
    if value.year > 2200:
        raise Refused(400, f"{field} is too far ahead")
    return value
