"""Checks on values that arrive in request bodies."""

import re

from . import clock
from .errors import bad_request

EMAIL = re.compile(r"[^@\s<>,;:\"]+@[^@\s<>,;:\"]+")
MAX_PLACES = 10_000


def text(body, field, max_length=200, required=True):
    value = body.get(field, "")
    if not isinstance(value, str):
        raise bad_request(f"'{field}' must be a string")
    value = value.strip()
    if required and not value:
        raise bad_request(f"'{field}' is required")
    # No line breaks or control characters: these values go into email subjects.
    if len(value) > max_length or (value and not value.isprintable()):
        raise bad_request(f"'{field}' must be one line of at most {max_length} characters")
    return value


def email(body):
    value = text(body, "email", max_length=254).lower()
    if not EMAIL.fullmatch(value):
        raise bad_request("'email' is not an email address")
    return value


def boolean(body, field):
    value = body.get(field, False)
    if not isinstance(value, bool):
        raise bad_request(f"'{field}' must be true or false")
    return value


def places(body):
    value = body.get("places")
    if type(value) is not int or not 1 <= value <= MAX_PLACES:
        raise bad_request(f"'places' must be a whole number from 1 to {MAX_PLACES}")
    return value


def future_time(body, field, now):
    try:
        value = clock.parse(body.get(field))
    except ValueError:
        raise bad_request(f"'{field}' must be a time such as 2027-05-01T08:00:00Z") from None
    if value <= now:
        raise bad_request(f"'{field}' must be in the future")
    return value
