"""Checks on values that arrive from outside."""

import re
from datetime import date

from .errors import Refusal

_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
_EMAIL = re.compile(r"[^@\s<>,;]+@[^@\s<>,;]+")


def text(value, field, missing, longest):
    """A non-blank piece of text, returned exactly as sent."""
    if not isinstance(value, str) or not value.strip():
        raise Refusal(missing, field)
    if len(value) > longest:
        raise Refusal(f"Please keep this to {longest} characters or fewer.", field)
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        raise Refusal("This contains characters that cannot be saved.", field)
    return value


def day(value, field):
    if isinstance(value, str) and _DATE.fullmatch(value):
        try:
            return date.fromisoformat(value)
        except ValueError:
            pass
    raise Refusal("Please give a real date, written like 2027-01-09.", field)


def email(value):
    """An email address in the one form we store and compare."""
    address = value.strip().lower() if isinstance(value, str) else ""
    if len(address) > 254 or not _EMAIL.fullmatch(address) or not address.isprintable():
        raise Refusal("Please give an email address.", "email")
    return address


def flag(data, name):
    value = data.get(name, False)
    if value is None:
        return False
    if not isinstance(value, bool):
        raise Refusal(f"{name} must be true or false.", name)
    return value
