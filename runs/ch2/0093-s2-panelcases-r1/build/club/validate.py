"""Checks on values that arrive from outside."""
import re

from . import timeutil
from .errors import Refused

EMAIL = re.compile(r"[^@\s,;<>\"()]+@[^@\s,;<>\"()]+")


def is_email(value):
    return isinstance(value, str) and len(value) <= 254 and bool(EMAIL.fullmatch(value))


def clean_email(value):
    """Remove stray spaces and check the result looks like one address."""
    if isinstance(value, str):
        value = "".join(value.split())
    if not is_email(value):
        raise Refused("That is not a valid email address.", 400)
    return value


def email_key(address):
    """Addresses are compared ignoring case and spaces."""
    return "".join(address.split()).lower()


def text(value, field, limit=200, required=True):
    if value is None and not required:
        return ""
    if not isinstance(value, str):
        raise Refused(f"'{field}' must be text.", 400)
    value = value.strip()
    if required and not value:
        raise Refused(f"'{field}' is required.", 400)
    if len(value) > limit:
        raise Refused(f"'{field}' is too long (at most {limit} characters).", 400)
    return value


def one_line(value, field, limit=200):
    return " ".join(text(value, field, limit).split())


def flag(value, field):
    if not isinstance(value, bool):
        raise Refused(f"'{field}' must be true or false.", 400)
    return value


def places(value):
    if type(value) is not int or not 1 <= value <= 10000:
        raise Refused("'places' must be a whole number, at least 1.", 400)
    return value


def future_time(value, now):
    try:
        moment = timeutil.parse(value)
    except (AttributeError, ValueError, OverflowError):
        raise Refused("'starts_at' must be a time like 2027-05-01T08:00:00Z.", 400)
    if moment <= now:
        raise Refused("That time has already passed.", 400)
    return moment
