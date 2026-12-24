"""Reading the values in a request body, refusing in plain words when one is wrong."""

from __future__ import annotations

from datetime import datetime

from .clock import read_time
from .dates import known_time_zone
from .refusals import bad_request

MISSING = object()


def text(body: dict, key: str, label: str, required: bool = True) -> str | None:
    value = body.get(key, MISSING)
    if value is MISSING or value is None:
        if required:
            raise bad_request(f"Please give the {label}.", f"{key}_required")
        return None
    if not isinstance(value, str):
        raise bad_request(f"The {label} must be written as text.", f"{key}_not_text")
    return value.strip()


def time(body: dict, key: str, label: str, required: bool = True) -> datetime | None:
    value = text(body, key, label, required)
    if value is None:
        return None
    try:
        return read_time(value)
    except ValueError:
        raise bad_request(f"The {label} must be a date and time such as 2027-05-01T08:00:00Z.", f"{key}_bad")


def whole_number(body: dict, key: str, label: str, required: bool = True) -> int | None:
    value = body.get(key, MISSING)
    if value is MISSING or value is None:
        if required:
            raise bad_request(f"Please give the {label}.", f"{key}_required")
        return None
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise bad_request(f"The {label} must be a whole number of zero or more.", f"{key}_bad")
    return value


def time_zone(body: dict, key: str = "timezone") -> str | None:
    """A time zone name, or None for none. The caller says whether the key was given."""
    value = body.get(key)
    if value is None:
        return None
    if not isinstance(value, str):
        raise bad_request("The time zone must be a name such as Europe/London, or null for none.", f"{key}_bad")
    if not known_time_zone(value):
        raise bad_request(f"We do not know a time zone called {value}. Please use a name such as "
                          "Asia/Bishkek.", f"{key}_unknown")
    return value


def reserve_limit(body: dict, key: str = "reserve_limit") -> int | None:
    """A whole number of zero or more, or None for no limit. The caller says whether the key was given."""
    value = body.get(key)
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise bad_request("The reserve limit must be a whole number of zero or more, or null for no limit.",
                          f"{key}_bad")
    return value


def one_line(body: dict, key: str, label: str, longest: int) -> str | None:
    """A line of text up to `longest` characters; None when the key is not in the body."""
    if key not in body:
        return None
    value = body[key]
    if not isinstance(value, str):
        raise bad_request(f"The {label} must be written as text.", f"{key}_not_text")
    value = value.strip()
    if "\n" in value or "\r" in value:
        raise bad_request(f"The {label} must be one line.", f"{key}_bad")
    if len(value) > longest:
        raise bad_request(f"The {label} can be at most {longest} characters long.", f"{key}_too_long")
    return value


def yes_or_no(body: dict, key: str, label: str) -> bool:
    value = body.get(key, False)
    if not isinstance(value, bool):
        raise bad_request(f"The {label} must be true or false.", f"{key}_bad")
    return value


def member_ids(body: dict, key: str, label: str) -> list[int] | None:
    value = body.get(key, MISSING)
    if value is MISSING:
        return None
    if not isinstance(value, list) or any(isinstance(item, bool) or not isinstance(item, int) for item in value):
        raise bad_request(f"The {label} must be a list of member numbers.", f"{key}_bad")
    return list(dict.fromkeys(value))
