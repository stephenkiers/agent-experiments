"""Reading values out of a request body."""

import re

from .errors import Refused

_EMAIL = re.compile(r"[^@\s,;<>\"]+@[^@\s,;<>\"]+")


def email_key(address):
    """Addresses are compared ignoring case and spaces."""
    return "".join(address.split()).casefold()


def is_email(address):
    return isinstance(address, str) and bool(_EMAIL.fullmatch("".join(address.split())))


def email(body):
    value = body.get("email")
    if not is_email(value):
        raise Refused(400, "Please give a valid email address.")
    return "".join(value.split())


def text(body, key, label, required=True, limit=200):
    value = body.get(key)
    if value is None and not required:
        return ""
    if not isinstance(value, str) or (required and not value.strip()):
        raise Refused(400, f"Please fill in the {label}.")
    value = " ".join(value.split())
    if len(value) > limit:
        raise Refused(400, f"Sorry, the {label} is too long.")
    return value


def whole_number(value, label, low=1, high=100_000):
    if type(value) is not int or not low <= value <= high:
        raise Refused(400, f"The {label} must be a sensible whole number.")
    return value


def flag(body, key, label):
    value = body.get(key, False)
    if not isinstance(value, bool):
        raise Refused(400, f"The {label} choice must be yes or no.")
    return value
