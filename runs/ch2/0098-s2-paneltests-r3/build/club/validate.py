"""Checks on what people type in."""
import re

from .errors import Invalid

_EMAIL = re.compile(r'[^@\s,;<>"]+@[^@\s,;<>"]+')


def looks_like_email(value):
    return isinstance(value, str) and bool(_EMAIL.fullmatch(value))


def email(value):
    """Returns the address without spaces. Compare addresses with email_key."""
    if isinstance(value, str):
        value = "".join(value.split())
    if not looks_like_email(value) or len(value) > 254:
        raise Invalid("Please give a valid email address.")
    return value


def email_key(address):
    return "".join(address.split()).lower()


def text(value, message, required=True):
    """One line of text: control characters and surplus spaces are removed."""
    if value is None and not required:
        return ""
    if not isinstance(value, str):
        raise Invalid(message)
    value = " ".join("".join(c if c.isprintable() else " " for c in value).split())
    if (required and not value) or len(value) > 200:
        raise Invalid(message)
    return value


def flag(value, name):
    if not isinstance(value, bool):
        raise Invalid("%s must be true or false." % name)
    return value


def places(value):
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= 10000:
        raise Invalid("A trip needs a whole number of places, at least 1.")
    return value


def known_fields(body, allowed):
    unknown = sorted(set(body) - set(allowed))
    if unknown:
        raise Invalid("These cannot be changed here: %s." % ", ".join(unknown))
