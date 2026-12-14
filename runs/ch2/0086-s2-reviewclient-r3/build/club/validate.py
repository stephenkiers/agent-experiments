"""Checks on single values that arrive from outside. Each raises Refused (400)."""

from __future__ import annotations

from datetime import tzinfo
from typing import List

from . import clock, limits
from .errors import bad_request


def text(value: object, field: str, *, required: bool = True, limit: int = limits.MAX_TEXT,
         multiline: bool = False) -> str:
    """Trimmed text; unless `multiline`, also on one line. Optional None becomes ""."""
    if value is None and not required:
        return ""
    if not isinstance(value, str):
        raise bad_request(f"{field} must be text.")
    value = value.strip() if multiline else " ".join(value.split())
    if required and not value:
        raise bad_request(f"{field} is required.")
    if len(value) > limit:
        raise bad_request(f"{field} is too long.")
    return value


def is_email(address: str) -> bool:
    """One plain address, no spaces."""
    local, at, domain = address.rpartition("@")
    if not (local and at and domain) or "@" in local or len(address) > limits.MAX_EMAIL:
        return False
    return not any(c.isspace() or c in ",;<>" for c in address)


def email(value: object) -> str:
    """Returns the address without spaces."""
    if not isinstance(value, str):
        raise bad_request("email is required.")
    address = "".join(value.split())
    if not is_email(address):
        raise bad_request("That doesn't look like an email address.")
    return address


def email_key(address: str) -> str:
    """Addresses are compared ignoring case and spaces."""
    return "".join(address.split()).casefold()


def flag(value: object, field: str) -> bool:
    """None counts as false."""
    if value is None:
        return False
    if not isinstance(value, bool):
        raise bad_request(f"{field} must be true or false.")
    return value


def whole_number(value: object, field: str, low: int = 1, high: int = limits.MAX_PLACES) -> int:
    """An int (not a bool) from `low` to `high`. Raises Refused 400."""
    if type(value) is not int or not low <= value <= high:
        raise bad_request(f"{field} must be a whole number from {low} to {high}.")
    return value


def id_list(value: object, field: str, message: str) -> List[int]:
    """At most MAX_CONTACTS ids. Raises Refused 400 with `message`."""
    if not isinstance(value, list) or len(value) > limits.MAX_CONTACTS:
        raise bad_request(message)
    ids = [item for item in value if type(item) is int and 0 < item < limits.MAX_ID]
    if len(ids) != len(value):
        raise bad_request(message)
    return ids


def moment(value: object, field: str, zone: tzinfo) -> int:
    """A time typed without an offset is club time (`zone`)."""
    try:
        if not isinstance(value, str):
            raise ValueError
        return clock.parse(value, zone)
    except (ValueError, OverflowError):
        raise bad_request(f"{field} must be a time that exists, like 2027-05-01T09:00.") from None
