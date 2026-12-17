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


MOST_ROOMS = 50
MOST_BEDS = 100
LONGEST_ROOM_NAME = 80
MOST_WISHES = 20


def rooms(body: dict) -> list[Room]:
    value = body.get("rooms")
    if not isinstance(value, list) or not all(isinstance(item, dict) for item in value):
        raise bad_request("Please give the rooms as a list, each with a name and a number of beds.",
                          "rooms_bad")
    if len(value) > MOST_ROOMS:
        raise bad_request(f"A trip can have at most {MOST_ROOMS} rooms.", "too_many_rooms")
    found = []
    for item in value:
        name = text(item, "name", "name of each room")
        if not name or len(name) > LONGEST_ROOM_NAME or not name.isprintable():
            raise bad_request(f"Each room needs a name of up to {LONGEST_ROOM_NAME} characters on one line.",
                              "room_name_bad")
        beds = whole_number(item, "beds", "number of beds in each room")
        if not 1 <= beds <= MOST_BEDS:
            raise bad_request(f"Each room needs between 1 and {MOST_BEDS} beds.", "beds_bad")
        found.append(Room(name, beds))
    if len({room.name.casefold() for room in found}) != len(found):
        raise bad_request("Two rooms on a trip cannot have the same name.", "room_name_repeated")
    return found


def addresses(body: dict, key: str) -> list[str]:
    value = body.get(key)
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise bad_request("Please give a list of the email addresses of the people to share with.",
                          f"{key}_bad")
    if len(value) > MOST_WISHES:
        raise bad_request(f"Please name at most {MOST_WISHES} people.", f"{key}_too_many")
    return [item.strip() for item in value]
