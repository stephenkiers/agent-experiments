"""Checks on the values clients send."""
import re
import unicodedata

from . import clock
from .errors import Refused

_EMAIL = re.compile(r"[^@\s,;<>\"]+@[^@\s,;<>\"]+")
MAX_PLACES = 10_000


def text(body, field, max_length=200, required=True, multiline=False):
    value = body.get(field, None if required else "")
    allowed = "\n\r\t" if multiline else ""
    if not isinstance(value, str) or len(value) > max_length or any(
        unicodedata.category(char) in ("Cc", "Cs", "Zl", "Zp") and char not in allowed
        for char in value
    ):
        shape = "text" if multiline else "a line of text"
        raise Refused(400, f"'{field}' must be {shape}, at most {max_length} characters")
    value = value.strip()
    if required and not value:
        raise Refused(400, f"'{field}' is required")
    return value


def message(body, required=False):
    """An organiser's own words, to go out in an email."""
    return text(body, "message", max_length=2000, required=required, multiline=True)


def email(value):
    """Return the address in the form it is stored and compared in."""
    if isinstance(value, str):
        value = value.strip().lower()
        if len(value) <= 254 and value.isprintable() and _EMAIL.fullmatch(value):
            return value
    raise Refused(400, "'email' must be an email address")


def flag(body, field):
    value = body.get(field, False)
    if not isinstance(value, bool):
        raise Refused(400, f"'{field}' must be true or false")
    return value


def number(value, field):
    """A whole number given in a query string."""
    if not re.fullmatch(r"\d{1,15}", value, re.ASCII):
        raise Refused(400, f"'{field}' must be a whole number")
    return int(value)


def places(body):
    value = body.get("places")
    if type(value) is not int or not 1 <= value <= MAX_PLACES:
        raise Refused(400, f"'places' must be a whole number from 1 to {MAX_PLACES}")
    return value


def future_time(body, field, now):
    try:
        value = clock.parse(body.get(field))
    except ValueError as error:
        raise Refused(400, f"'{field}': {error}") from None
    if value <= now:
        raise Refused(400, f"'{field}' must be in the future")
    return value


def only(body, allowed):
    unknown = set(body) - set(allowed)
    if unknown:
        raise Refused(400, f"Cannot change: {', '.join(sorted(unknown))}")
