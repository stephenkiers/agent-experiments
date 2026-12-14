"""Checking values that arrive in a request body."""

from .errors import Refused
from .settings import parse_time


def text(body, name, maximum, blank=False):
    value = body.get(name)
    if not isinstance(value, str):
        raise Refused(400, f"'{name}' is needed, as text.")
    value = value.strip()
    if not value and not blank:
        raise Refused(400, f"'{name}' must not be blank.")
    if len(value) > maximum:
        raise Refused(400, f"'{name}' is too long.")
    try:
        value.encode()
    except UnicodeEncodeError:
        raise Refused(400, f"'{name}' is not valid text.") from None
    return value


def flag(body, name):
    value = body.get(name, False)
    if not isinstance(value, bool):
        raise Refused(400, f"'{name}' must be true or false.")
    return value


def places(body):
    value = body.get("places")
    if type(value) is not int or not 1 <= value <= 10_000:
        raise Refused(400, "'places' must be a whole number, at least 1.")
    return value


def future_time(body, name, now):
    try:
        value = parse_time(body.get(name))
    except (ValueError, OverflowError):
        raise Refused(400, f"'{name}' must be a time like 2027-05-01T08:00:00Z.") from None
    # The upper limit leaves room for date arithmetic.
    if not now < value or value.year > 9000:
        raise Refused(400, f"'{name}' must be in the future.")
    return value
