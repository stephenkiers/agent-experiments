"""Checking what arrives in requests and settings. Bad input raises Refused(400)."""
from __future__ import annotations

import re
from typing import Any

from . import clock, limits
from .errors import Refused

EMAIL = re.compile(r'^[^@\s<>,;:"()\[\]\\]+@[^@\s<>,;:"()\[\]\\]+$')
Body = dict[str, Any]


def text(body: Body, key: str, limit: int, required: bool = True) -> str:
    value = body.get(key)
    if value is None:
        value = ""
    if not isinstance(value, str):
        raise Refused(400, f"'{key}' must be text.")
    value = " ".join(value.split())  # also stops line breaks reaching email subjects
    if required and not value:
        raise Refused(400, f"'{key}' is needed.")
    if len(value) > limit:
        raise Refused(400, f"'{key}' is too long (at most {limit} characters).")
    return value


def clean_email(value: str) -> str:
    """The address without any spaces. Compare addresses with .casefold() as well."""
    return "".join(value.split())


def is_email(value: str) -> bool:
    return (len(value) <= limits.EMAIL_MAX and value.isprintable()
            and EMAIL.match(value) is not None)


def email(body: Body, key: str = "email") -> str:
    value = body.get(key)
    if not isinstance(value, str):
        raise Refused(400, "An email address is needed.")
    value = clean_email(value)
    if not is_email(value):
        raise Refused(400, "That does not look like an email address.")
    return value


def flag(body: Body, key: str) -> bool:
    value = body.get(key, False)
    if not isinstance(value, bool):
        raise Refused(400, f"'{key}' must be true or false.")
    return value


def places(body: Body) -> int:
    value = body.get("places")
    if type(value) is not int or not 1 <= value <= limits.PLACES_MAX:
        raise Refused(400, "'places' must be a whole number, 1 or more.")
    return value


def future_time(body: Body, key: str, now: int) -> int:
    value = body.get(key)
    try:
        if not isinstance(value, str):
            raise ValueError
        moment = clock.parse(value)
    except ValueError:
        raise Refused(400, f"'{key}' must be a time such as 2027-05-01T08:00:00Z.") from None
    if moment <= now:
        raise Refused(400, f"'{key}' must be in the future.")
    if moment > now + limits.TRIP_DAYS_AHEAD_MAX * limits.DAY:
        raise Refused(400, f"'{key}' is too far ahead.")
    return moment
