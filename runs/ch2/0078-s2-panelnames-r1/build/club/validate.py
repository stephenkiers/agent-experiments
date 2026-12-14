"""Checks on values people type in."""

import re

from .errors import Refused

EMAIL = re.compile(r'[^@\s,;<>"]+@[^@\s,;<>"]+')


def clean_email(text):
    """Spaces are never part of an address."""
    return "".join(text.split())


def email_key(text):
    """What two addresses are compared by: case and spaces don't count."""
    return clean_email(text).casefold()


def is_email(text):
    return len(text) <= 254 and text.isprintable() and EMAIL.fullmatch(text) is not None


def email(value):
    if not isinstance(value, str) or not is_email(clean_email(value)):
        raise Refused(400, "Please give a valid email address.")
    return clean_email(value)


def line(value, what, *, limit=200, required=True):
    """A single line of text, with runs of white space tidied up."""
    if value is None and not required:
        return ""
    if not isinstance(value, str):
        raise Refused(400, f"Please give the {what} as text.")
    text = " ".join(value.split())
    if required and not text:
        raise Refused(400, f"Please give the {what}.")
    if len(text) > limit:
        raise Refused(400, f"The {what} is too long.")
    return text


def paragraphs(value, what, *, limit=5000):
    if value is None:
        return ""
    if not isinstance(value, str) or len(value) > limit:
        raise Refused(400, f"Please give the {what} as text of at most {limit} characters.")
    return value.strip()


def flag(value, what):
    if not isinstance(value, bool):
        raise Refused(400, f"Please give {what} as true or false.")
    return value


def whole_number(value, what, *, lowest=1, highest=10000):
    if type(value) is not int or not lowest <= value <= highest:
        raise Refused(400, f"The {what} must be a whole number from {lowest} to {highest}.")
    return value
