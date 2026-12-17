"""Email address helpers."""

import re

_EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


def normalise_email(value):
    """Addresses are compared ignoring case and spaces."""
    return "".join(value.split()).lower()


def is_email(value):
    return bool(_EMAIL.fullmatch(value))
