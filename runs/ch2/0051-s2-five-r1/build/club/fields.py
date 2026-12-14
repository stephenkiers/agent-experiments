"""Checks on values arriving in request bodies."""

from .config import parse_time
from .errors import Refused


def text(value, name, required=True, max_length=200):
    if not isinstance(value, str):
        raise Refused(400, f"{name} must be text")
    value = value.strip()
    if required and not value:
        raise Refused(400, f"{name} is needed")
    if len(value) > max_length:
        raise Refused(400, f"{name} is too long (at most {max_length} characters)")
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        raise Refused(400, f"{name} contains characters that cannot be saved") from None
    return value


def boolean(value, name):
    if not isinstance(value, bool):
        raise Refused(400, f"{name} must be true or false")
    return value


def whole_number(value, name, minimum=1, maximum=10_000):
    if type(value) is not int or not minimum <= value <= maximum:
        raise Refused(400, f"{name} must be a whole number from {minimum} to {maximum}")
    return value


def time(value, name):
    if isinstance(value, str):
        try:
            moment = parse_time(value)
            if 2000 <= moment.year <= 9000:
                return moment
        except (ValueError, OverflowError):
            pass
    raise Refused(400, f"{name} must be a time like 2027-05-01T08:00:00Z")
