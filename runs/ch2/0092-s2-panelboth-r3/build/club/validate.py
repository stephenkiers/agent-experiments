"""Checks on values that arrive from outside."""
from . import clock
from .errors import bad_input


def text(value, field, limit=200, allow_empty=False):
    """A single line of text, trimmed. Line breaks are refused because these go into email."""
    if not isinstance(value, str):
        raise bad_input(f"{field} must be text.")
    value = value.strip()
    if not value and not allow_empty:
        raise bad_input(f"{field} must not be empty.")
    if len(value) > limit or not value.isprintable():
        raise bad_input(f"{field} is too long or contains line breaks or control characters.")
    return value


def clean_email(value):
    """Spaces never matter in an address, so they are removed."""
    return "".join(value.split())


def email_key(value):
    return clean_email(value).lower()


def email(value, field="email"):
    if not isinstance(value, str):
        raise bad_input(f"{field} must be text.")
    address = clean_email(value)
    local, at, domain = address.partition("@")
    if (not (local and at and domain) or "@" in domain or len(address) > 254
            or not address.isprintable() or any(c in address for c in ',;<>"')):
        raise bad_input(f"{field} is not a valid email address.")
    return address


def boolean(value, field):
    if not isinstance(value, bool):
        raise bad_input(f"{field} must be true or false.")
    return value


def places(value):
    if type(value) is not int or not 1 <= value <= 10_000:
        raise bad_input("places must be a whole number, at least 1.")
    return value


def future_time(value, now):
    try:
        moment = clock.parse(value)
    except ValueError:
        raise bad_input("starts_at must be a time such as 2027-05-01T08:00:00Z.") from None
    if moment.year >= 9000:
        raise bad_input("starts_at is too far in the future.")
    if moment <= now:
        raise bad_input("starts_at must be in the future.")
    return clock.to_text(moment)
