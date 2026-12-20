"""Checking what people send us."""
import re

from .errors import Refused

_EMAIL = re.compile(r"[^@,;<>()\"\\\x00-\x1f\x7f]+@[^@,;<>()\"\\\x00-\x1f\x7f]+")


def email_key(address):
    """Addresses are compared ignoring case and spaces."""
    return "".join(address.split()).lower()


def clean_email(value):
    """The address without spaces, or None if it isn't one."""
    if not isinstance(value, str) or not _encodable(value):
        return None
    address = "".join(value.split())
    if len(address) > 254 or not _EMAIL.fullmatch(address):
        return None
    return address


def email(value):
    address = clean_email(value)
    if address is None:
        raise Refused(400, "Please give a valid email address.")
    return address


def text(value, what, required=True, limit=200, lines=False):
    """A string, trimmed. Line breaks are only kept where `lines` is set."""
    if value is None and not required:
        return ""
    if not isinstance(value, str) or not _encodable(value):
        raise Refused(400, f"The {what} must be text.")
    value = value.strip() if lines else " ".join(value.split())
    if required and not value:
        raise Refused(400, f"Please give the {what}.")
    if len(value) > limit:
        raise Refused(400, f"The {what} is too long (the most is {limit} characters).")
    return value


def flag(value, what):
    if not isinstance(value, bool):
        raise Refused(400, f"The {what} setting must be true or false.")
    return value


def whole_number(value, what, low=1, high=100000):
    if type(value) is not int or not low <= value <= high:
        raise Refused(400, f"The {what} must be a whole number from {low} to {high}.")
    return value


def _encodable(value):
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True
