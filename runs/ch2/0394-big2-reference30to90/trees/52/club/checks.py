"""Reading the values in a request body, refusing in plain words when one is wrong."""

from __future__ import annotations

from datetime import datetime

from .clock import is_time_zone, read_time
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


def known_as(body: dict, key: str = "known_as") -> str | None:
    """One word of up to 30 characters, or None for none (null, left empty, or only spaces)."""
    value = body.get(key)
    if value is None:
        return None
    if not isinstance(value, str):
        raise bad_request("The name people use must be written as text, or null for none.", f"{key}_not_text")
    value = value.strip()
    if not value:
        return None
    if len(value) > 30 or any(ch.isspace() for ch in value):
        raise bad_request("The name people use must be one word of up to 30 characters.", f"{key}_bad")
    return value


def one_line(body: dict, key: str, label: str, longest: int) -> str | None:
    """Optional text on a single line; None when left out. A null is refused: it is not text."""
    if key not in body:
        return None
    value = body[key]
    if not isinstance(value, str):
        raise bad_request(f"The {label} must be written as text.", f"{key}_not_text")
    value = value.strip()
    if len(value.splitlines()) > 1:
        raise bad_request(f"The {label} must be a single line.", f"{key}_bad")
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


def time_zone(body: dict, key: str) -> str | None:
    """A time zone name, or None when the value is null or left out."""
    name = text(body, key, "time zone", required=False)
    if name is not None and not is_time_zone(name):
        raise bad_request("That is not a time zone we know; use a name such as Asia/Bishkek.", f"{key}_bad")
    return name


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


GRADES = ("easy", "moderate", "hard")


def grade(body: dict, key: str = "grade") -> str | None:
    """One of the grades, or None for null; the caller checks that the key is there."""
    value = body.get(key)
    if value is None:
        return None
    if not isinstance(value, str) or value not in GRADES:
        raise bad_request("The grade must be easy, moderate or hard, or null for none.", f"{key}_bad")
    return value


def distance_km(body: dict, key: str = "distance_km") -> float | None:
    """A number above 0 and up to 100 with at most one figure after the point, or None for null."""
    value = body.get(key)
    if value is None:
        return None
    if (isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 < value <= 100
            or round(value * 10) / 10 != value):
        raise bad_request("The distance must be a number of kilometres above 0 and up to 100, "
                          "with at most one figure after the point, or null for none.", f"{key}_bad")
    return int(value) if value == int(value) else value


def emergency_contact(body: dict) -> dict:
    """{"name", "phone"}, each text of 1 to 100 characters once trimmed."""
    contact = {}
    for key, label in (("name", "emergency contact's name"), ("phone", "emergency contact's phone number")):
        value = body.get(key)
        if not isinstance(value, str) or not 1 <= len(value.strip()) <= 100:
            raise bad_request(f"The {label} must be text of 1 to 100 characters.", f"emergency_{key}_bad")
        contact[key] = value.strip()
    return contact


def places_kept(body: dict) -> int | None:
    """The places kept back, or None when the body does not mention them; null is not a number."""
    if "places_kept" not in body:
        return None
    value = body["places_kept"]
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise bad_request("The places kept must be a whole number of zero or more.", "places_kept_bad")
    return value
