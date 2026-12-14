"""Checking what arrives in request bodies."""
import re

from . import clock
from .errors import Refused

_YEAR_2200 = 7_258_118_400
_EMAIL = re.compile(r'[^@\s,;<>"]+@[^@\s,;<>"]+\.[^@\s,;<>"]+')


def text(value, what, *, required=True, limit=200):
    """A single line of text, trimmed."""
    if value is None and not required:
        return ""
    if not isinstance(value, str):
        raise Refused(f"{what} must be text.", 400)
    value = value.strip()
    if required and not value:
        raise Refused(f"{what} is needed.", 400)
    if len(value) > limit or any(ord(ch) < 32 or ch in "\x7f  " for ch in value):
        raise Refused(f"{what} must be one line of at most {limit} characters.", 400)
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        raise Refused(f"{what} contains characters that can't be stored.", 400) from None
    return value


def email_key(address):
    """How addresses are compared: ignoring case and spaces."""
    return "".join(address.split()).lower()


def email(value):
    address = text(value, "An email address", limit=254)
    address = "".join(address.split())
    if not _EMAIL.fullmatch(address):
        raise Refused("That doesn't look like an email address.", 400)
    return address


def flag(value, what):
    if not isinstance(value, bool):
        raise Refused(f"{what} must be true or false.", 400)
    return value


def places(value):
    if type(value) is not int or not 1 <= value <= 10_000:
        raise Refused("The number of places must be a whole number, at least 1.", 400)
    return value


def future_time(value, now):
    try:
        moment = clock.parse_iso(value)
    except ValueError:
        raise Refused("The start time must look like 2027-05-01T08:00:00Z.", 400) from None
    if moment >= _YEAR_2200:  # also keeps date arithmetic well inside its limits
        raise Refused("The start time is too far ahead.", 400)
    if moment <= now:
        raise Refused("The start time must be in the future.", 400)
    return moment
