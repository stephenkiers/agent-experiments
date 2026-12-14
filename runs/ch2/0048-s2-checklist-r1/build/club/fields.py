"""Checking what arrives in request bodies."""
import re

from . import clock
from .errors import Refused


def text(value, name, *, limit=200, required=True) -> str:
    """A single line of text, with runs of white space collapsed."""
    if not isinstance(value, str):
        raise Refused(400, f"{name} must be text")
    value = " ".join(value.split())
    if required and not value:
        raise Refused(400, f"{name} is required")
    if len(value) > limit:
        raise Refused(400, f"{name} is too long (at most {limit} characters)")
    return value


def normal_email(value) -> str:
    """Addresses are compared ignoring case and spaces."""
    return "".join(value.split()).lower() if isinstance(value, str) else ""


def email(value) -> str:
    address = normal_email(value)
    if len(address) > 254 or not re.fullmatch(r"[^@,;<>]+@[^@,;<>]+", address):
        raise Refused(400, "a valid email address is required")
    return address


def boolean(value, name) -> bool:
    if not isinstance(value, bool):
        raise Refused(400, f"{name} must be true or false")
    return value


def whole_number(value, name) -> int:
    if type(value) is not int or not 1 <= value <= 10_000:
        raise Refused(400, f"{name} must be a whole number, 1 or more")
    return value


def moment(value, name) -> int:
    try:
        return clock.parse(value)
    except (AttributeError, ValueError, OverflowError):
        raise Refused(400, f"{name} must be a time such as 2027-05-01T08:00:00Z") from None
