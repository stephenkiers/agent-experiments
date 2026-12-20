"""Reading the values in a request body, refusing in plain words when one is wrong."""

from __future__ import annotations

import re
from datetime import date, datetime

from .clock import read_time
from .refusals import bad_request
from .zones import is_known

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


def optional_line(body: dict, key: str, label: str, longest: int) -> str | None:
    """One line of text, possibly empty; None when the request does not mention it."""
    if key not in body:
        return None
    value = body[key]
    if not isinstance(value, str):
        raise bad_request(f"The {label} must be written as text.", f"{key}_not_text")
    value = value.strip()
    if len(value.splitlines()) > 1:
        raise bad_request(f"The {label} must be a single line.", f"{key}_not_one_line")
    if len(value) > longest:
        raise bad_request(f"The {label} can be at most {longest} characters.", f"{key}_too_long")
    return value


def time(body: dict, key: str, label: str, required: bool = True) -> datetime | None:
    value = text(body, key, label, required)
    if value is None:
        return None
    try:
        return read_time(value)
    except ValueError:
        raise bad_request(f"The {label} must be a date and time such as 2027-05-01T08:00:00Z.", f"{key}_bad")


def day(values: list[str]) -> str:
    """The one `date` of a query, a real day written `YYYY-MM-DD`."""
    if len(values) == 1 and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", values[0]):
        try:
            return date.fromisoformat(values[0]).isoformat()
        except ValueError:
            pass
    raise bad_request("The date must be a day such as 2027-05-01.", "date_bad")


def time_zone(body: dict) -> str | None:
    """A known time zone name, or None (also when the request has none)."""
    value = text(body, "timezone", "time zone", required=False)
    if value is not None and not is_known(value):
        raise bad_request("The time zone must be a name we know, such as Europe/London.", "timezone_bad")
    return value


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
