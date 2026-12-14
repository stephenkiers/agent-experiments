"""Checking the values that arrive in request bodies."""
from . import clock
from .errors import Refused


def text(body, key, required=False, limit=200):
    value = body.get(key)
    if value is None:
        value = ""
    if not isinstance(value, str):
        raise Refused(f"{key} must be text", 400)
    value = value.strip()
    if required and not value:
        raise Refused(f"{key} is needed", 400)
    if len(value) > limit:
        raise Refused(f"{key} is too long", 400)
    return value


def boolean(body, key):
    value = body.get(key, False)
    if not isinstance(value, bool):
        raise Refused(f"{key} must be true or false", 400)
    return value


def whole_number(value, key, minimum=1):
    if not isinstance(value, int) or isinstance(value, bool) or not minimum <= value <= 100_000:
        raise Refused(f"{key} must be a whole number, at least {minimum}", 400)
    return value


def moment(body, key):
    try:
        return clock.parse(text(body, key, required=True))
    except (ValueError, OverflowError):
        raise Refused(f"{key} must be a time like 2027-05-01T08:00:00Z", 400)
