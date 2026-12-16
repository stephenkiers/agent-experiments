"""Checking what arrives in request bodies."""

import re

from .errors import Refused

_EMAIL = re.compile(r"^[^@,;<>]+@[^@,;<>]+$")


def text(value, message, limit=200, optional=False):
    """A one-line piece of text. Line breaks would end up in mail subjects.

    With optional=True the text may be empty (meaning "none")."""
    if not isinstance(value, str):
        raise Refused(400, message)
    cleaned = " ".join("".join(c if c.isprintable() else " " for c in value).split())
    if (not cleaned and not optional) or len(cleaned) > limit:
        raise Refused(400, message)
    return cleaned


def clean_email(value):
    """The address with every space removed."""
    address = "".join(value.split()) if isinstance(value, str) else ""
    if len(address) > 254 or not address.isprintable() or not _EMAIL.match(address):
        raise Refused(400, "Please give a valid email address.")
    return address


def email_key(address):
    """What two addresses are compared by."""
    return "".join(address.split()).casefold()


def whole_number(value, message, low=0, high=100_000):
    if type(value) is not int or not low <= value <= high:
        raise Refused(400, message)
    return value
