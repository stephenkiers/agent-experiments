"""Reading the values in a request body, refusing in plain words when one is wrong."""

from __future__ import annotations

from datetime import datetime

from .clock import read_time
from .records import Room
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


def rooms(body: dict) -> list[Room]:
    """The list of rooms sent by an organiser: each a name of its own and at least one bed."""
    value = body.get("rooms")
    if not isinstance(value, list) or not all(isinstance(item, dict) for item in value):
        raise bad_request("Please give the rooms as a list, each with a name and a number of beds.", "rooms_bad")
    found: list[Room] = []
    for item in value:
        name = text(item, "name", "room name")
        if not name:
            raise bad_request("Please give every room a name.", "name_required")
        if any(room.name.casefold() == name.casefold() for room in found):
            raise bad_request(f"Two rooms are called {name}; each needs its own name.", "room_name_repeated")
        beds = whole_number(item, "beds", "number of beds")
        if beds < 1:
            raise bad_request("Every room needs at least one bed.", "beds_bad")
        found.append(Room(name, beds))
    return found


def addresses(body: dict, key: str) -> list[str]:
    value = body.get(key)
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise bad_request("Please give a list of email addresses.", f"{key}_bad")
    return [item.strip() for item in value]
