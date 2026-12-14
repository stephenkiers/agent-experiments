"""Checking the values that arrive in requests."""
import re
import unicodedata

from . import clock
from .errors import Refused

EMAIL = re.compile(r'[^@\s,;<>"]+@[^@\s,;<>"]+')
MAX_PLACES = 10_000


def only(body, *allowed):
    """Refuse fields we would otherwise silently ignore."""
    unknown = set(body) - set(allowed)
    if unknown:
        raise Refused(400, f"cannot change: {', '.join(sorted(unknown))}")


def text(body, name, required=True, limit=200):
    value = body.get(name)
    if value is None and not required:
        return ""
    # Control characters are refused: a newline in a title would end up in an
    # email subject line.
    if not isinstance(value, str) or not value.isprintable() or len(value) > limit:
        raise Refused(400, f"'{name}' must be one line of text, at most {limit} characters")
    value = value.strip()
    if required and not value:
        raise Refused(400, f"'{name}' must not be empty")
    return value


def long_text(body, name, limit=5000):
    """Optional text that may run over several lines."""
    value = body.get(name)
    if value is None:
        return ""
    if isinstance(value, str):
        value = value.replace("\r\n", "\n").strip()
    if (not isinstance(value, str) or len(value) > limit
            or any(unicodedata.category(c) in ("Cc", "Cs") and c not in "\n\t" for c in value)):
        raise Refused(400, f"'{name}' must be text, at most {limit} characters")
    return value


def email(body):
    """Spaces are dropped. (The database ignores case when comparing.)"""
    value = body.get("email")
    if isinstance(value, str):
        value = "".join(value.split())
    if (not isinstance(value, str) or len(value) > 254 or not value.isprintable()
            or not EMAIL.fullmatch(value)):
        raise Refused(400, "'email' is not an email address")
    return value


def flag(body, name):
    value = body.get(name, False)
    if not isinstance(value, bool):
        raise Refused(400, f"'{name}' must be true or false")
    return value


def whole_number(body, name, high):
    value = body.get(name)
    # bool is a kind of int in Python, so rule it out by name.
    if not isinstance(value, int) or isinstance(value, bool) or not 1 <= value <= high:
        raise Refused(400, f"'{name}' must be a whole number from 1 to {high}")
    return value


def places(body):
    return whole_number(body, "places", MAX_PLACES)


def future_time(body, name, now):
    try:
        value = clock.parse(body[name])
    except (KeyError, AttributeError, ValueError, OverflowError):
        raise Refused(400, f"'{name}' must be a time such as 2027-05-01T08:00:00Z") from None
    if value <= now:
        raise Refused(400, f"'{name}' must be in the future")
    return value
