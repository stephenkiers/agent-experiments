"""Checks on the text people send in."""

import re
from datetime import date

from .errors import Refusal


def text(value, field, label, max_length):
    """A non-blank string no longer than `max_length`, returned as sent."""
    if not isinstance(value, str) or not value.strip():
        raise Refusal(f"Please give {label}.", field)
    if len(value) > max_length:
        raise Refusal(f"Please keep {label} to {max_length} characters or fewer.", field)
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        raise Refusal(f"There is a character in {label} that cannot be read.", field) from None
    return value


def day(value, field, label):
    """A date written 2027-01-09."""
    if isinstance(value, str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        try:
            return date.fromisoformat(value)
        except ValueError:
            pass
    raise Refusal(f"Please give {label} as a real date, like 2027-01-09.", field)
