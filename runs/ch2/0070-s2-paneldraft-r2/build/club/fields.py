"""Checking the values that arrive in request bodies."""

import unicodedata

from . import clock
from .errors import Refused


def text(body, key, required=True, max_length=200):
    value = body.get(key)
    if value is None and not required:
        return ""
    if not isinstance(value, str):
        raise Refused(400, f"'{key}' must be text.")
    value = value.strip()
    if required and not value:
        raise Refused(400, f"'{key}' is required.")
    # No line breaks or other control characters: these end up in email subjects.
    control = any(unicodedata.category(c) in ("Cc", "Cs", "Zl", "Zp") for c in value)
    if control or len(value) > max_length:
        raise Refused(400, f"'{key}' is too long or has characters that are not allowed.")
    return value


def flag(body, key):
    value = body.get(key, False)
    if not isinstance(value, bool):
        raise Refused(400, f"'{key}' must be true or false.")
    return value


def whole_number(body, key, low, high):
    value = body.get(key)
    if type(value) is not int or not low <= value <= high:
        raise Refused(400, f"'{key}' must be a whole number from {low} to {high}.")
    return value


def time(body, key):
    try:
        return clock.parse(body.get(key))
    except (ValueError, OverflowError):
        raise Refused(400, f"'{key}' must be a time like 2027-05-01T08:00:00Z.")


def email_key(address):
    """Addresses are compared ignoring case and spaces."""
    return "".join(address.split()).lower()


def email(body, key="email"):
    value = body.get(key)
    address = "".join(value.split()) if isinstance(value, str) else ""
    local, at, domain = address.partition("@")
    if not (local and at and domain) or "@" in domain or len(address) > 254 \
            or not address.isprintable() or any(c in address for c in ",;<>"):
        raise Refused(400, "That is not a valid email address.")
    return address
