"""Checking what callers send."""
from . import clock
from .errors import Refused


def text(value, what, limit=200, required=True, multiline=False):
    if value is None and not required:
        return ""
    if not isinstance(value, str):
        raise Refused(f"{what} must be text.", 400)
    value = value.strip()
    if required and not value:
        raise Refused(f"{what} is needed.", 400)
    if len(value) > limit:
        raise Refused(f"{what} is too long.", 400)
    joiner = chr(0x200D)  # holds some emoji together
    if any(not (c.isprintable() or c.isspace() or c == joiner) for c in value) \
            or (not multiline and len(value.splitlines()) > 1):
        raise Refused(f"{what} has characters that aren't allowed.", 400)
    return value


def flag(value, what):
    if not isinstance(value, bool):
        raise Refused(f"{what} must be true or false.", 400)
    return value


def whole(value, what, low=1, high=10_000):
    if type(value) is not int or not low <= value <= high:
        raise Refused(f"{what} must be a whole number from {low} to {high}.", 400)
    return value


def moment(value, what):
    try:
        return clock.parse(value)
    except (ValueError, TypeError, AttributeError, OverflowError):
        raise Refused(f"{what} must be a time like 2027-05-01T08:00:00Z.", 400)
