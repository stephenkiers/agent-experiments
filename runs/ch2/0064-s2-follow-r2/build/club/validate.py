"""Checks on values that come from requests."""

import unicodedata

from . import clock
from .errors import Refused


def text(value, field, limit=200, required=True):
    if value is None and not required:
        return ""
    if not isinstance(value, str) or (required and not value.strip()) or len(value) > limit:
        raise Refused(400, f"'{field}' must be text of at most {limit} characters.")
    value = value.strip()
    if any(unicodedata.category(c) in ("Cc", "Cs") for c in value):
        raise Refused(400, f"'{field}' must be a single line of ordinary text.")
    return value


def email(value):
    address = text(value, "email", 254).lower()
    local, at, domain = address.partition("@")
    if not (local and at and domain) or "@" in domain or any(c.isspace() or c in ",;<>" for c in address):
        raise Refused(400, "'email' must be a single email address.")
    return address


def boolean(value, field):
    if not isinstance(value, bool):
        raise Refused(400, f"'{field}' must be true or false.")
    return value


def whole_number(value, field):
    if not isinstance(value, int) or isinstance(value, bool) or not 1 <= value <= 10000:
        raise Refused(400, f"'{field}' must be a whole number from 1 to 10000.")
    return value


def future_time(value, field, now):
    try:
        moment = clock.parse(text(value, field))
    except (ValueError, OverflowError):
        raise Refused(400, f"'{field}' must be a time such as 2027-05-01T08:00:00Z.")
    if moment <= now:
        raise Refused(400, f"'{field}' must be in the future.")
    return moment
