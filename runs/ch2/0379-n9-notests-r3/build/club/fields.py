"""Refusals, and checking what callers send."""

import re

from .clock import parse_time

EMAIL = re.compile(r'[^@\s,;<>"]+@[^@\s,;<>"]+')


class Refused(Exception):
    def __init__(self, status, code, message):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


def invalid(message):
    return Refused(400, "invalid", message)


def text(value, name, required=True, limit=200):
    """One line of text with tidy spacing."""
    if value is None and not required:
        return ""
    if not isinstance(value, str):
        raise invalid(f"Please give {name} as text.")
    value = " ".join(value.split())
    if required and not value:
        raise invalid(f"Please give {name}.")
    if len(value) > limit:
        raise invalid(f"The {name} is too long.")
    return value


def email_key(address):
    """Addresses are compared ignoring case and spaces."""
    return "".join(address.split()).lower()


def email(value):
    address = "".join(text(value, "an email address", limit=254).split())
    if not EMAIL.fullmatch(address):
        raise invalid("That does not look like an email address.")
    return address


def flag(value, name):
    if not isinstance(value, bool):
        raise invalid(f"Please give {name} as true or false.")
    return value


def whole_number(value, name):
    if type(value) is not int or not 1 <= value <= 100000:
        raise invalid(f"Please give {name} as a whole number, at least 1.")
    return value


def time(value, name):
    try:
        return parse_time(value)
    except (AttributeError, TypeError, ValueError, OverflowError):
        raise invalid(f"Please give {name} as a time such as 2027-05-01T08:00:00Z.")
