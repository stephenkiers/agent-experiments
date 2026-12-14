"""Checks on values taken from request bodies."""
from . import clock
from .errors import Refused


def text(body, field, required=True, limit=200, multiline=False):
    value = body.get(field)
    if value is None:
        value = ""
    if not isinstance(value, str):
        raise Refused(f"{field} must be text")
    value = value.strip()
    if not multiline:
        value = " ".join(value.split())  # no line breaks in anything that reaches a subject
    if required and not value:
        raise Refused(f"{field} is required")
    if len(value) > limit:
        raise Refused(f"{field} must be at most {limit} characters")
    return value


def email(body):
    value = text(body, "email", limit=254)
    local, _, domain = "".join(value.split()).partition("@")
    if not local or not domain or "@" in domain or "," in value or ";" in value:
        raise Refused("email is not a valid address")
    return "".join(value.split())


def email_key(address):
    """Addresses are compared ignoring case and spaces."""
    return "".join(address.split()).casefold()


def flag(body, field):
    value = body.get(field, False)
    if not isinstance(value, bool):
        raise Refused(f"{field} must be true or false")
    return value


def whole_number(value, field):
    if type(value) is not int or not 0 < value < 1_000_000:
        raise Refused(f"{field} must be a whole number above zero")
    return value


def future_time(body, field, now):
    try:
        moment = clock.parse(text(body, field))
    except (ValueError, OverflowError):
        raise Refused(f"{field} must be a time like 2027-05-01T08:00:00Z") from None
    if moment <= now:
        raise Refused(f"{field} must be in the future")
    return clock.format(moment)
