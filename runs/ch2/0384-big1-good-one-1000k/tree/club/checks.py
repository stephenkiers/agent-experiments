"""Reading the values in a request body, refusing in plain words when one is wrong."""

from __future__ import annotations

import re
from datetime import date, datetime

from .clock import read_time
from .refusals import bad_request
from .zones import known_zone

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
    value = body.get(key)
    if value is None:
        return None
    if not isinstance(value, str):
        raise bad_request("The time zone must be a name such as Asia/Bishkek, or null for none.", f"{key}_bad")
    if known_zone(value) is None:
        raise bad_request(f"We do not know a time zone called {value}. Please use a name such as Asia/Bishkek.",
                          f"{key}_bad")
    return value


MEETING_POINT_LENGTH = 200


def meeting_point(body: dict) -> str | None:
    """The meeting point of a trip, one line of up to 200 characters; None when not given."""
    if "meeting_point" not in body:
        return None
    value = body["meeting_point"]
    if not isinstance(value, str):
        raise bad_request("The meeting point must be written as text.", "meeting_point_not_text")
    value = value.strip()
    if "\n" in value or "\r" in value:
        raise bad_request("The meeting point must be on one line.", "meeting_point_bad")
    if len(value) > MEETING_POINT_LENGTH:
        raise bad_request(f"The meeting point must be at most {MEETING_POINT_LENGTH} characters.",
                          "meeting_point_long")
    return value


_DAY = re.compile(r"\d{4}-\d{2}-\d{2}")


def read_day(value: object) -> date | None:
    """A calendar day written YYYY-MM-DD, or None when it is not a real one."""
    if not isinstance(value, str) or not _DAY.fullmatch(value):
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def day(body: dict, key: str, label: str) -> date | None:
    """A day in the body, or None when it is absent or null; anything else but a real day is refused."""
    value = body.get(key)
    if value is None:
        return None
    found = read_day(value)
    if found is None:
        raise bad_request(f"The {label} must be a real date written like 2027-05-01.", f"{key}_bad")
    return found


def reserve_limit(body: dict) -> tuple[bool, int | None]:
    """(whether it was given, the limit): a whole number of zero or more, or null for no limit."""
    if "reserve_limit" not in body:
        return False, None
    value = body["reserve_limit"]
    if value is None:
        return True, None
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise bad_request("The waiting list limit must be a whole number of zero or more, or null for no "
                          "limit.", "reserve_limit_bad")
    return True, value
