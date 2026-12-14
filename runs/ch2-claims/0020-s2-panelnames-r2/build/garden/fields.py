"""Checks on values that arrive in request bodies."""

import re
from datetime import date

from .errors import bad_input

_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
_EMAIL = re.compile(r"[^@\s,;<>\x00-\x1f\x7f]+@[^@\s,;<>\x00-\x1f\x7f]+")


def text(body, field, reason, longest=1000):
    """A string that is not blank, exactly as sent."""
    value = body.get(field)
    if not isinstance(value, str) or not value.strip():
        raise bad_input(reason, field)
    if len(value) > longest:
        raise bad_input(f"The {field} is too long; please keep it under {longest} characters.", field)
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        raise bad_input(f"The {field} contains characters that cannot be read.", field)
    return value


def calendar_date(body, field, reason):
    value = body.get(field)
    if isinstance(value, str) and _DATE.fullmatch(value):
        try:
            return date.fromisoformat(value)
        except ValueError:
            pass
    raise bad_input(reason, field)


def email_address(body):
    reason = "Please give a valid email address."
    value = text(body, "email", reason, longest=254).strip()
    if not _EMAIL.fullmatch(value):
        raise bad_input(reason, "email")
    return value


def email_key(email):
    """Two addresses that differ only in capitals are the same person."""
    return email.strip().casefold()


def flag(body, field, default):
    value = body.get(field)
    if value is None:
        return default
    if not isinstance(value, bool):
        raise bad_input(f"The {field} field must be true or false.", field)
    return value
