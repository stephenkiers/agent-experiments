"""Checks on what callers send."""
import unicodedata

from .clock import parse, stamp
from .errors import invalid


def text(value, field, required=True, limit=200):
    if value is None and not required:
        return ""
    if not isinstance(value, str):
        raise invalid(f"{field} must be text.")
    value = value.strip()
    if required and not value:
        raise invalid(f"{field} is needed.")
    # No control characters or line breaks: these values go into email headers and lines.
    if len(value) > limit or any(unicodedata.category(c) in ("Cc", "Cs", "Zl", "Zp") for c in value):
        raise invalid(f"{field} must be a single line of at most {limit} characters.")
    return value


def email(value):
    """Return the address without spaces; email_key() is how two are compared."""
    if not isinstance(value, str):
        raise invalid("email is needed.")
    address = "".join(value.split())
    local, at, domain = address.rpartition("@")
    if not (local and at and domain) or len(address) > 254 or not address.isprintable():
        raise invalid("That is not an email address.")
    return address


def email_key(address):
    return "".join(address.split()).casefold()


def boolean(value, field):
    if type(value) is not bool:
        raise invalid(f"{field} must be true or false.")
    return value


def places(value):
    if type(value) is not int or not 1 <= value <= 10000:
        raise invalid("places must be a whole number of at least 1.")
    return value


def future_time(value, now):
    try:
        moment = parse(value)
    except ValueError:
        raise invalid("starts_at must be a time such as 2027-05-01T08:00:00Z.")
    if moment <= now:
        raise invalid("starts_at must be in the future.")
    if moment.year > 9000:
        raise invalid("starts_at is too far ahead.")
    return stamp(moment)


def only(body, *allowed):
    extra = sorted(set(body) - set(allowed))
    if extra:
        raise invalid(f"This cannot be set here: {', '.join(extra)}.")
