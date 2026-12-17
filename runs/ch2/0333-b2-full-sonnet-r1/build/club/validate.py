"""Checks on what callers send."""
import re

from . import clock
from .errors import Refused


def invalid(message):
    return Refused("invalid_input", message)


def text(value, what, required=True, limit=200):
    if value is None and not required:
        return ""
    if not isinstance(value, str):
        raise invalid(f"{what} must be text.")
    value = value.strip()
    if required and not value:
        raise invalid(f"{what} is needed.")
    if len(value) > limit or any(ord(c) < 32 or ord(c) == 127 for c in value):
        raise invalid(f"{what} is too long or has characters that are not allowed.")
    return value


def email(value):
    """The address without any spaces."""
    address = "".join(text(value, "An email address", limit=254).split())
    if not re.fullmatch(r"[^@,;<>]+@[^@,;<>]+", address):
        raise invalid("That does not look like an email address.")
    return address


def email_key(address):
    """Addresses are compared ignoring case and spaces."""
    return "".join(address.split()).casefold()


def flag(value, what):
    if not isinstance(value, bool):
        raise invalid(f"{what} must be true or false.")
    return value


def number(value, what):
    if type(value) is not int or not 0 < value < 10**9:
        raise invalid(f"{what} must be a whole number of at least 1.")
    return value


def future_time(value, now):
    try:
        moment = clock.parse(value)
    except (ValueError, OverflowError):
        raise invalid("The start time must look like 2027-05-01T08:00:00Z.") from None
    if not now < moment or moment.year > 9000:
        raise invalid("The start time must be in the future.")
    return clock.stamp(moment)
