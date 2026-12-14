"""Tidying and checking what people type."""
import re

from .errors import Refused

_EMAIL = re.compile(r'[^@\s,;<>"]+@[^@\s,;<>"]+\.[^@\s,;<>"]+')


def clean_email(value):
    """The address with any spaces removed, or None if it does not look like one."""
    if not isinstance(value, str):
        return None
    value = "".join(value.split())
    return value if len(value) <= 254 and _EMAIL.fullmatch(value) else None


def email_key(value):
    """Addresses are compared ignoring case and spaces."""
    return "".join(value.split()).lower()


def line(value, field, required=True, limit=200):
    """A single line of text: new lines and runs of spaces are collapsed."""
    if value is None and not required:
        return ""
    if not isinstance(value, str):
        raise Refused("bad_request", f"{field} must be text.")
    value = " ".join(value.split())
    if required and not value:
        raise Refused("bad_request", f"{field} is needed.")
    if len(value) > limit:
        raise Refused("bad_request", f"{field} is too long (at most {limit} characters).")
    return value


def short_name(name):
    """'Mary Olive Oatley' -> 'Mary O.', as shown to other members."""
    parts = name.split()
    if len(parts) < 2:
        return name
    return f"{parts[0]} {parts[-1][0].upper()}."
