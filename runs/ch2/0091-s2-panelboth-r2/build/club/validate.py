"""Checks on what callers send."""

from . import clock
from .errors import BadInput

MAX_PLACES = 10_000
MAX_TIME = 200_000_000_000  # thousands of years off; keeps date sums in range


def text(value, field, max_length=100, required=True):
    """A single line of text, trimmed."""
    if value is None and not required:
        return ""
    if not isinstance(value, str):
        raise BadInput(f"bad_{field}", f"Please give the {field} as text.")
    value = value.strip()
    if required and not value:
        raise BadInput(f"bad_{field}", f"Please give a {field}.")
    if len(value) > max_length:
        raise BadInput(f"bad_{field}", f"That {field} is too long.")
    if value and not value.isprintable():
        raise BadInput(f"bad_{field}", f"The {field} must be a single line of ordinary text.")
    return value


def email_key(address):
    """Addresses are the same if they match ignoring case and spaces."""
    return "".join(address.split()).lower()


def is_email(address):
    local, at, domain = address.partition("@")
    return bool(at and local and domain and "@" not in domain and len(address) <= 254
                and address.isprintable() and not any(c in address for c in ' ,;<>()"'))


def email(value):
    """The address with any spaces taken out."""
    address = "".join(value.split()) if isinstance(value, str) else ""
    if not is_email(address):
        raise BadInput("bad_email", "That doesn't look like an email address.")
    return address


def boolean(value, field):
    if not isinstance(value, bool):
        raise BadInput(f"bad_{field}", f"'{field}' must be true or false.")
    return value


def places(value):
    if type(value) is not int or not 1 <= value <= MAX_PLACES:
        raise BadInput("bad_places", "A trip needs a whole number of places, at least 1.")
    return value


def future_time(value, now):
    try:
        seconds = clock.parse(value)
    except ValueError:
        raise BadInput("bad_starts_at",
                       "Give the start as a time such as 2027-05-01T08:00:00Z.") from None
    if seconds > MAX_TIME:
        raise BadInput("bad_starts_at", "That start is too far in the future.")
    if seconds <= now:
        raise BadInput("start_in_past", "A trip must start in the future.")
    return seconds
