"""Checks on the values that arrive in request bodies."""
from .errors import Refused

LARGEST = 1_000_000


def clean(value):
    """One line of text: no control characters or doubled spaces."""
    printable = "".join(c if c.isprintable() else " " for c in value)
    return " ".join(printable.split())


def text(value, name, limit=200):
    if not isinstance(value, str) or not clean(value):
        raise Refused(400, f"Please give a {name}.")
    if len(clean(value)) > limit:
        raise Refused(400, f"That {name} is too long.")
    return clean(value)


def email(value):
    address = value.strip() if isinstance(value, str) else ""
    local, at, domain = address.rpartition("@")
    if (not local or not at or not domain or len(address) > 254
            or any(c.isspace() or not c.isprintable() for c in address)):
        raise Refused(400, "Please give a valid email address.")
    return address


def whole_number(value, name):
    if type(value) is not int or not 1 <= value <= LARGEST:
        raise Refused(400, f"{name} must be a whole number of at least 1.")
    return value
