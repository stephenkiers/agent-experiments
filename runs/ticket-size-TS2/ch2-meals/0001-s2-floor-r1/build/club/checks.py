"""Reading the values in a request body, refusing in plain words when one is wrong."""

from __future__ import annotations

import math
from datetime import datetime

from .clock import read_time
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


def words(body: dict, key: str, label: str) -> list[str] | None:
    """A list of words such as allergies, without blanks or repeats. None if not given."""
    value = body.get(key)
    if value is None:
        return None
    if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
        raise bad_request(f"The {label} must be a list of words.", f"{key}_bad")
    return list(dict.fromkeys(item.strip() for item in value if item.strip()))


def amount(body: dict, key: str, label: str, most: float = 1_000_000) -> float:
    value = body.get(key)
    if (isinstance(value, bool) or not isinstance(value, (int, float))
            or not 0 <= value <= most or not math.isfinite(value)):
        raise bad_request(f"The {label} must be a number from 0 to {most:,}.", f"{key}_bad")
    return value


def one_of(body: dict, key: str, label: str, choices: tuple[str, ...]) -> str:
    value = text(body, key, label)
    if value not in choices:
        raise bad_request(f"The {label} must be one of: {', '.join(choices)}.", f"{key}_bad")
    return value
