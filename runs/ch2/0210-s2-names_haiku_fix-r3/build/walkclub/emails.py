"""Email addresses: one rule for what is valid, and one for when two addresses are the same."""

import re

_PATTERN = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


def clean_email(value):
    """The stored form of an address: spaces removed."""
    return "".join(value.split())


def is_email(value):
    return isinstance(value, str) and bool(_PATTERN.fullmatch(clean_email(value)))


def email_key(value):
    """Two addresses are the same member if their keys match: ignores case and spaces."""
    return clean_email(value).lower()
