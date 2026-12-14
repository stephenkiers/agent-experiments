"""Checks on values that come from outside."""
import re

from .errors import bad

EMAIL = re.compile(r"[^@\s,;<>\"()]+@[^@\s,;<>\"()]+")


def clean_email(value):
    """The address with all spaces removed, or None if it is not an address."""
    if not isinstance(value, str):
        return None
    address = "".join(value.split())
    if len(address) > 254 or not EMAIL.fullmatch(address) or not address.isprintable():
        return None
    return address


def email_key(address):
    """Addresses are compared ignoring case and spaces."""
    return "".join(address.split()).casefold()


def text(value, what, required=True, limit=200):
    """A single line of text, trimmed."""
    if value is None and not required:
        return ""
    if not isinstance(value, str):
        raise bad(f"The {what} must be text.")
    value = " ".join(value.split())
    if required and not value:
        raise bad(f"Please give a {what}.")
    if len(value) > limit or (value and not value.isprintable()):
        raise bad(f"The {what} is too long or has characters we cannot use.")
    return value


def boolean(value, what):
    if not isinstance(value, bool):
        raise bad(f"{what} must be true or false.")
    return value
