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


def zone_name(body: dict, key: str = "timezone") -> str | None:
    """A time zone name such as Asia/Bishkek, or None for none. Anything else is refused."""
    from .zones import is_zone_name
    value = body.get(key)
    if value is None:
        return None
    if not isinstance(value, str):
        raise bad_request("The time zone must be written as text, such as Asia/Bishkek, or be null.",
                          f"{key}_not_text")
    value = value.strip()
    if not is_zone_name(value):
        raise bad_request("That is not a time zone we know; please give a name such as Asia/Bishkek.",
                          f"{key}_bad")
    return value


MEETING_POINT_LENGTH = 200


def meeting_point(body: dict) -> str | None:
    """Where a walk meets: one line of up to 200 characters; empty text clears it. None if not given."""
    if "meeting_point" not in body:
        return None
    value = body["meeting_point"]
    if not isinstance(value, str):
        raise bad_request("The meeting point must be written as text.", "meeting_point_not_text")
    value = value.strip()
    if "\n" in value or "\r" in value:
        raise bad_request("The meeting point must be on one line.", "meeting_point_bad")
    if len(value) > MEETING_POINT_LENGTH:
        raise bad_request(f"The meeting point can be at most {MEETING_POINT_LENGTH} characters.",
                          "meeting_point_long")
    return value


def reserve_limit(body: dict) -> object:
    """How long a trip's waiting list may grow: a whole number of 0 or more, or None for no limit.
    MISSING if the body does not say."""
    if "reserve_limit" not in body:
        return MISSING
    value = body["reserve_limit"]
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise bad_request("The waiting list limit must be a whole number of zero or more, or null for no limit.",
                          "reserve_limit_bad")
    return value


def calendar_day(value: object, label: str, code: str) -> str | None:
    """A calendar day written YYYY-MM-DD, or None for none. Anything else is refused."""
    import re
    from datetime import date
    if value is None:
        return None
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value.strip()):
        raise bad_request(f"The {label} must be a day written like 2027-05-01.", code)
    try:
        date.fromisoformat(value.strip())
    except ValueError:
        raise bad_request(f"The {label} is not a real date; please write the day like 2027-05-01.", code)
    return value.strip()
