"""Reading the values in a request body, refusing in plain words when one is wrong."""

from __future__ import annotations

from datetime import datetime

from .records import read_time
from .records import bad_request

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


MEETING_POINT_MAX = 200


def meeting_point(body: dict) -> str | None:
    """The meeting point, or None when not given. Empty text means "clear it"."""
    value = text(body, "meeting_point", "meeting point", False)
    if value is None:
        return None
    if len(value) > MEETING_POINT_MAX:
        raise bad_request(f"The meeting point must be {MEETING_POINT_MAX} characters or fewer.", "meeting_point_long")
    if any(ch in value for ch in "\r\n\u2028\u2029\x0b\x0c\x85"):
        raise bad_request("The meeting point must be on one line.", "meeting_point_bad")
    return value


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


def reserve_limit(body: dict):
    """The waiting-list limit: MISSING when not given, None for no limit, else a whole number."""
    value = body.get("reserve_limit", MISSING)
    if value is MISSING or value is None:
        return value
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise bad_request("The waiting list limit must be a whole number of zero or more, or null for no limit.",
                          "reserve_limit_bad")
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


def time_zone(value: object) -> str | None:
    """A member's time zone from a request: a known zone name, or null for none."""
    from .records import zone_named
    if value is None:
        return None
    if not isinstance(value, str):
        raise bad_request("The time zone must be written as text, such as Europe/London, or be null.", "timezone_not_text")
    if zone_named(value) is None:
        raise bad_request(f"{value.strip() or 'That'} is not a time zone we know. Please use a name such as Europe/London.",
                          "timezone_bad")
    return value.strip()
