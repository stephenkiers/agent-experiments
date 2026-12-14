"""Checking what comes in with a request."""

import re

from . import clock
from .errors import Refused


def text(body, name, *, required=True, limit=200):
    value = body.get(name, "")
    if not isinstance(value, str) or len(value) > limit:
        raise Refused(400, f"{name} must be text of at most {limit} characters")
    value = value.strip()
    if required and not value:
        raise Refused(400, f"{name} is needed")
    return value


def email(body, name="email"):
    value = text(body, name).lower()
    if not re.fullmatch(r"[^@\s,;<>]+@[^@\s,;<>]+", value):
        raise Refused(400, f"{name} is not an email address")
    return value


def flag(body, name):
    value = body.get(name, False)
    if not isinstance(value, bool):
        raise Refused(400, f"{name} must be true or false")
    return value


def places(body):
    value = body.get("places")
    if type(value) is not int or not 1 <= value <= 10_000:
        raise Refused(400, "places must be a whole number, 1 or more")
    return value


def future_time(body, name, now):
    try:
        value = clock.parse(body.get(name))
    except (ValueError, OverflowError):
        raise Refused(400, f"{name} must be a time like 2027-05-01T08:00:00Z") from None
    if value <= now:
        raise Refused(400, f"{name} must be in the future")
    return value
