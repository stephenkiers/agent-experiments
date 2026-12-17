"""Checks on values that arrive in request bodies."""
import re
import unicodedata

from .clock import format_time, parse_time
from .errors import ApiError

MAX_PLACES = 10_000
_EMAIL = re.compile(r"[^@\s,;<>\"]+@[^@\s,;<>\"]+")


def text(value, field, max_length=200, required=True):
    """A single line of text, trimmed."""
    if not isinstance(value, str):
        raise ApiError(400, f"{field} must be a string")
    value = value.strip()
    # Categories C*: control characters, lone surrogates and the like.
    if any(unicodedata.category(c) in ("Cc", "Cs", "Zl", "Zp") for c in value):
        raise ApiError(400, f"{field} has characters that are not allowed")
    if required and not value:
        raise ApiError(400, f"{field} is required")
    if len(value) > max_length:
        raise ApiError(400, f"{field} is too long")
    return value


def email(value):
    address = text(value, "email", max_length=254).lower()
    if not _EMAIL.fullmatch(address):
        raise ApiError(400, "email is not a valid address")
    return address


def boolean(value, field):
    if not isinstance(value, bool):
        raise ApiError(400, f"{field} must be true or false")
    return value


def places(value):
    if type(value) is not int or not 1 <= value <= MAX_PLACES:
        raise ApiError(400, f"places must be a whole number from 1 to {MAX_PLACES}")
    return value


def future_time(value, now, field):
    try:
        moment = parse_time(value)
    except ValueError:
        raise ApiError(400, f"{field} must be a time like 2027-05-01T08:00:00Z") from None
    if moment <= now:
        raise ApiError(400, f"{field} must be in the future")
    return format_time(moment)
