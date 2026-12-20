"""Reading the values in a request body, refusing in plain words when one is wrong."""

from __future__ import annotations

from datetime import datetime

from .clock import read_time
from .refusals import bad_request
from .sorting import Room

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


def rooms(body: dict) -> list[Room]:
    value = body.get("rooms")
    if not isinstance(value, list) or not all(isinstance(item, dict) for item in value):
        raise bad_request("Please give the rooms as a list, each with a name and a number of beds.", "rooms_bad")
    found = []
    for item in value:
        name = text(item, "name", "room's name")
        beds = whole_number(item, "beds", "number of beds")
        if not name:
            raise bad_request("Please give every room a name.", "name_required")
        if beds < 1:
            raise bad_request("Every room needs at least one bed.", "beds_bad")
        if any(room.name == name for room in found):
            raise bad_request(f"Two rooms are both called {name}.", "room_name_twice")
        found.append(Room(name, beds, yes_or_no(item, "accessible", "accessible mark")))
    return found


def addresses(body: dict, key: str) -> list[str] | None:
    if key not in body:
        return None
    value = body[key]
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise bad_request("Please give your bunkmates as a list of email addresses.", f"{key}_bad")
    return value
