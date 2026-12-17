"""Checks on values that arrive in request bodies."""
import re

from . import clock
from .errors import Refused

EMAIL = re.compile(r"[^@\s,;<>]+@[^@\s,;<>]+")


def text(value, field, required=True):
    if not isinstance(value, str) or len(value) > 200:
        raise Refused(400, f"{field} must be text of at most 200 characters")
    value = " ".join(value.split())
    if required and not value:
        raise Refused(400, f"{field} is required")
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


def places(value):
    if type(value) is not int or not 1 <= value <= 10000:
        raise Refused(400, "places must be a whole number, 1 or more")
    return value


def future_time(value, now):
    try:
        moment = clock.parse(value)
    except (ValueError, AttributeError, OverflowError):
        raise Refused(400, "starts_at must be a time like 2027-05-01T08:00:00Z")
    if not now < moment or moment.year > 9000:
        raise Refused(400, "starts_at must be in the future")
    return clock.stamp(moment)
