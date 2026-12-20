"""Checks on the values callers send."""
from . import clock
from .errors import bad_request


def text(data, field, required=True, limit=200):
    """A single line of text with tidy spaces. Optional fields may be left out or blank."""
    value = data.get(field)
    if value is None and not required:
        return ""
    if not isinstance(value, str):
        raise bad_request(f"{field} must be text.")
    value = " ".join("".join(c if c.isprintable() else " " for c in value).split())
    if required and not value:
        raise bad_request(f"{field} must not be blank.")
    if len(value) > limit:
        raise bad_request(f"{field} is too long.")
    return value


def email_key(address):
    """Addresses are compared ignoring case and spaces."""
    return "".join(address.split()).lower()


def email(data):
    value = data.get("email")
    if not isinstance(value, str):
        raise bad_request("email is needed.")
    value = "".join(value.split())
    local, _, domain = value.partition("@")
    if not local or not domain or "@" in domain or not value.isprintable() or len(value) > 254:
        raise bad_request("That is not an email address.")
    return value


def flag(data, field):
    value = data.get(field, False)
    if not isinstance(value, bool):
        raise bad_request(f"{field} must be true or false.")
    return value


def whole_number(data, field, low=1, high=100_000):
    value = data.get(field)
    if type(value) is not int or not low <= value <= high:
        raise bad_request(f"{field} must be a whole number of at least {low}.")
    return value


def time(data, field):
    value = data.get(field)
    try:
        return clock.parse(value)
    except (AttributeError, TypeError, ValueError):
        raise bad_request(f"{field} must be a time like 2027-05-01T08:00:00Z.") from None
