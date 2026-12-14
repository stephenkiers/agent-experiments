"""Checks on everything that comes from outside. Each raises Refused (400) on bad input."""

from __future__ import annotations

import datetime as dt
import os
import re
import unicodedata

from . import limits, times
from .errors import Refused, StartupError

EMAIL = re.compile(r"[^@\s,;<>\"]+@[^@\s,;<>\"]+")
LINK_BASE = re.compile(r"https?://[^\s?#]+")
SENDER_NAME = re.compile(r"(outbox)?|[A-Za-z_][\w.]*:[A-Za-z_]\w*")
DIGITS = re.compile(r"[0-9]+")


def bad(message: str) -> Refused:
    """The refusal (400) to raise for bad input."""
    return Refused(message, 400)


def text(value: object, field: str, limit: int, required: bool = True,
         multiline: bool = False) -> str:
    """Trimmed text, with no control characters (line breaks allowed if multiline)."""
    if value is None and not required:
        return ""
    if not isinstance(value, str):
        raise bad(f"{field} must be text")
    value = value.strip()
    allowed = "\r\n\t" if multiline else ""
    if any(unicodedata.category(c) in ("Cc", "Cs") and c not in allowed for c in value):
        raise bad(f"{field} contains characters that are not allowed")
    if required and not value:
        raise bad(f"{field} is required")
    if len(value) > limit:
        raise bad(f"{field} is too long (at most {limit} characters)")
    return value


def title(value: object) -> str:
    """A required trip title. Raises Refused (400)."""
    return text(value, "title", limits.MAX_TITLE)


def description(value: object) -> str:
    """An optional, possibly multi-line, trip description. Raises Refused (400)."""
    return text(value, "description", limits.MAX_DESCRIPTION, required=False, multiline=True)


def person_name(value: object, field: str = "name", required: bool = True) -> str:
    """A member's or guest's name. Raises Refused (400)."""
    return text(value, field, limits.MAX_NAME, required=required)


def phone(value: object) -> str:
    """An optional phone number. Raises Refused (400)."""
    return text(value, "phone", limits.MAX_PHONE, required=False)


def reason(value: object) -> str:
    """An optional reason for cancelling. Raises Refused (400)."""
    return text(value, "reason", limits.MAX_REASON, required=False, multiline=True)


def email(value: object) -> str:
    """A trimmed email address. Raises Refused (400) if it is not one."""
    address = text(value, "email", limits.MAX_EMAIL)
    if not EMAIL.fullmatch(address):
        raise bad("that is not an email address")
    return address


def email_key(value: str) -> str:
    """Addresses are compared ignoring case and spaces."""
    return "".join(value.split()).lower()


def is_link_base(value: str) -> bool:
    """Whether '?token=...' can safely be added to this address. Never fails."""
    return len(value) <= limits.MAX_URL and LINK_BASE.fullmatch(value) is not None


def flag(value: object, field: str) -> bool:
    """True or false, false if absent. Raises Refused (400) otherwise."""
    if value is None:
        return False
    if not isinstance(value, bool):
        raise bad(f"{field} must be true or false")
    return value


def whole(value: object, field: str, low: int, high: int) -> int:
    """A whole number (not true or false) from low to high. Raises Refused (400)."""
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise bad(f"{field} must be a whole number from {low} to {high}")
    return value


def places(value: object) -> int:
    """A trip's number of places. Raises Refused (400)."""
    return whole(value, "places", 1, limits.MAX_PLACES)


def record_id(value: object, field: str) -> int:
    """An id given in a request body."""
    return whole(value, field, 1, limits.MAX_ID)


def id_text(value: str, field: str) -> int:
    """An id given in a path or query string."""
    if len(value) > limits.MAX_ID_DIGITS or not DIGITS.fullmatch(value):
        raise bad(f"{field} must be an id number")
    return int(value)


def count_text(value: str | None, field: str, default: int, low: int, high: int) -> int:
    """An optional number in a query string."""
    if value is None:
        return default
    if len(value) > len(str(high)) or not DIGITS.fullmatch(value):
        raise bad(f"{field} must be a whole number from {low} to {high}")
    return whole(int(value), field, low, high)


def query_flag(value: str | None, field: str) -> bool:
    """A true/false query value, false if absent. Raises Refused (400)."""
    if value is None:
        return False
    if value.lower() in ("1", "true", "yes"):
        return True
    if value.lower() in ("0", "false", "no"):
        return False
    raise bad(f"{field} must be true or false")


def future_time(value: object, field: str, now: dt.datetime) -> str:
    """Stored form of a time after `now`. Raises Refused (400) if it is not a zoned ISO 8601 time,
    is not in the future or is absurdly far off."""
    try:
        parsed = times.parse(value)
    except (ValueError, OverflowError):
        raise bad(f"{field} must be a time like 2027-05-01T08:00:00Z") from None
    if parsed <= now:
        raise bad(f"{field} must be in the future")
    if parsed.year > limits.MAX_YEAR:
        raise bad(f"{field} is too far ahead")
    return times.iso(parsed)


# --- environment variables, checked once at startup -------------------------

def port(value: str) -> int:
    """PORT as a number. Raises StartupError."""
    digits = len(value) <= len(str(limits.MAX_PORT)) and DIGITS.fullmatch(value)
    if not digits or not 0 < int(value) <= limits.MAX_PORT:
        raise StartupError(f"PORT must be a number from 1 to {limits.MAX_PORT}")
    return int(value)


def data_dir(value: str) -> str:
    """DATA_DIR, which need not exist yet. Raises StartupError."""
    if not value.strip() or len(value) > limits.MAX_PATH:
        raise StartupError("DATA_DIR must be the path of a folder")
    if os.path.exists(value) and not os.path.isdir(value):
        raise StartupError("DATA_DIR is not a folder")
    return value


def organiser_email(value: str) -> str:
    """ORGANISER_EMAIL. Raises StartupError."""
    try:
        return email(value)
    except Refused:
        raise StartupError("ORGANISER_EMAIL must be an email address") from None


def sender_name(value: str) -> str:
    """MAIL_SENDER, checked for form only. Raises StartupError."""
    if not SENDER_NAME.fullmatch(value):
        raise StartupError("MAIL_SENDER must be 'outbox' or 'module:ClassName'")
    return value
