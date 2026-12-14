"""Checks on values that arrive in request bodies."""

import unicodedata

from . import clock
from .errors import Refused


def text(value, field, required=True, longest=200):
    """A single line of text, trimmed."""
    if value is None and not required:
        return ""
    # No control characters or line breaks: these values go into email subjects.
    if not isinstance(value, str) or any(
            unicodedata.category(c) in ("Cc", "Cs", "Zl", "Zp") for c in value):
        raise Refused(400, f"'{field}' must be a line of text")
    value = value.strip()
    if required and not value:
        raise Refused(400, f"'{field}' is needed")
    if len(value) > longest:
        raise Refused(400, f"'{field}' is too long")
    return value


def email(value):
    """Return (address, key).  Keys ignore case and spaces."""
    if not isinstance(value, str):
        raise Refused(400, "'email' must be an email address")
    address = "".join(value.split())
    local, _, domain = address.partition("@")
    if (not local or not domain or "@" in domain or len(address) > 254
            or not address.isprintable() or any(c in ',;<>"' for c in address)):
        raise Refused(400, "'email' must be one email address")
    return address, address.lower()


def flag(value, field):
    if not isinstance(value, bool):
        raise Refused(400, f"'{field}' must be true or false")
    return value


def whole_number(value, field, lowest, highest):
    if not isinstance(value, int) or isinstance(value, bool) or not lowest <= value <= highest:
        raise Refused(400, f"'{field}' must be a whole number from {lowest} to {highest}")
    return value


def future_time(work, value, field):
    """A time to come.  Without an offset it is read as club time."""
    try:
        parsed = clock.parse(value, work.config.zone)
    except (AttributeError, TypeError, ValueError, OverflowError):
        raise Refused(400, f"'{field}' must be a time like 2027-05-01T08:00:00Z")
    if parsed <= work.now:
        raise Refused(400, f"'{field}' must be in the future")
    return clock.stored(parsed)
