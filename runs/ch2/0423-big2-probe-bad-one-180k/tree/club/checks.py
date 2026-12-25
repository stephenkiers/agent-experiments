"""Reading the values in a request body, refusing in plain words when one is wrong."""

from __future__ import annotations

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


def days(body: dict):
    """The number of days of a trip in a request: a whole number from 1 to 30, or MISSING when not mentioned."""
    value = body.get("days", MISSING)
    if value is MISSING:
        return value
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= 30:
        raise bad_request("The days of a trip must be a whole number from 1 to 30.", "days_bad")
    return value


def duties(body: dict):
    """The duties in a request, [{"name", "people"}] (no repeats), or MISSING when not mentioned."""
    value = body.get("duties", MISSING)
    if value is MISSING:
        return value
    message = ("The duties must be a list of names, each of one line of 1 to 60 characters and used once, "
               "each with the number of people wanted, a whole number of 1 or more.")
    if not isinstance(value, list):
        raise bad_request(message, "duties_bad")
    found, seen = [], set()
    for item in value:
        if not isinstance(item, dict):
            raise bad_request(message, "duties_bad")
        name, people = item.get("name"), item.get("people")
        if not isinstance(name, str) or "\n" in name or "\r" in name or not 1 <= len(name.strip()) <= 60:
            raise bad_request(message, "duties_bad")
        if isinstance(people, bool) or not isinstance(people, int) or people < 1 or duty_key(name) in seen:
            raise bad_request(message, "duties_bad")
        seen.add(duty_key(name))
        found.append({"name": name.strip(), "people": people})
    return found


def duty_key(name: str) -> str:
    return name.strip().casefold()


def reserve_limit(body: dict):
    """The waiting-list limit in a request: a whole number of zero or more, None for no limit, or
    MISSING when the request does not mention it."""
    value = body.get("reserve_limit", MISSING)
    if value is MISSING or value is None:
        return value
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise bad_request("The waiting list limit must be a whole number of zero or more, or null.",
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


def timezone(body: dict, key: str = "timezone") -> str | None:
    """A time zone name such as Asia/Bishkek, or null for none."""
    value = body.get(key)
    if value is None:
        return None
    if not isinstance(value, str):
        raise bad_request("The time zone must be written as text, such as Asia/Bishkek, or be null.",
                          f"{key}_not_text")
    from .clock import known_zone
    if not known_zone(value):
        raise bad_request(f"We do not know a time zone called {value}. Please use a name such as Asia/Bishkek.",
                          f"{key}_bad")
    return value


GRADES = ("easy", "moderate", "hard")


def grade(body: dict):
    """The grade in a request: easy, moderate or hard, None to clear, MISSING when not mentioned."""
    value = body.get("grade", MISSING)
    if value is MISSING or value is None:
        return value
    if not isinstance(value, str) or value not in GRADES:
        raise bad_request("The grade must be easy, moderate or hard, or null for none.", "grade_bad")
    return value


def needs_trips_grade(body: dict):
    """The grade of the walks a trip needs: easy, moderate or hard, None for any, MISSING when not mentioned."""
    value = body.get("needs_trips_grade", MISSING)
    if value is MISSING or value is None:
        return value
    if not isinstance(value, str) or value not in GRADES:
        raise bad_request("The grade of the walks needed must be easy, moderate or hard, or null for any.",
                          "needs_trips_grade_bad")
    return value


def distance_km(body: dict):
    """The distance: a number above 0 and up to 100 with one figure after the point at most."""
    value = body.get("distance_km", MISSING)
    if value is MISSING or value is None:
        return value
    problem = bad_request("The distance must be a number of kilometres above 0 and up to 100, with at most "
                          "one figure after the point, or null for none.", "distance_km_bad")
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise problem
    if value != value or not 0 < value <= 100:
        raise problem
    if round(value * 10) / 10 != value:
        raise problem
    return int(value) if value == int(value) else value


def emergency(body: dict) -> dict:
    """An emergency contact: a name and a phone number, each 1 to 100 characters."""
    found = {}
    for key, label in (("name", "name"), ("phone", "phone number")):
        value = text(body, key, f"emergency contact's {label}")
        if not value or len(value) > 100:
            raise bad_request(f"The emergency contact's {label} must be 1 to 100 characters long.",
                              f"emergency_{key}_bad")
        found[key] = value
    return found


def kit(body: dict):
    """The whole list of kit: names of 1 to 60 characters, none twice, counts of 1 or more."""
    value = body.get("kit", MISSING)
    if value is MISSING:
        return value
    message = ("The kit must be a list of items, each with a one-line name of 1 to 60 characters, not listed "
               "twice, and a whole number count of 1 or more.")
    if not isinstance(value, list):
        raise bad_request(message, "kit_bad")
    seen, items = set(), []
    for item in value:
        if not isinstance(item, dict):
            raise bad_request(message, "kit_bad")
        name, count = item.get("name"), item.get("count")
        if not isinstance(name, str) or isinstance(count, bool) or not isinstance(count, int) or count < 1:
            raise bad_request(message, "kit_bad")
        name = name.strip()
        if not 1 <= len(name) <= 60 or any(char in name for char in "\r\n") or name.lower() in seen:
            raise bad_request(message, "kit_bad")
        seen.add(name.lower())
        items.append({"name": name, "count": count})
    return items


def known_as(body: dict) -> str | None:
    """One word of up to 30 characters, or null (or empty text) for none."""
    value = body.get("known_as")
    if value is None:
        return None
    if not isinstance(value, str):
        raise bad_request("The name used must be written as text, or be null for none.", "known_as_not_text")
    value = value.strip()
    if any(char.isspace() for char in value):
        raise bad_request("The name used must be one word, with no spaces in it.", "known_as_bad")
    if len(value) > 30:
        raise bad_request("The name used must be at most 30 characters long.", "known_as_too_long")
    return value or None


def meeting_point(body: dict) -> str | None:
    """One line, up to 200 characters; None when the body says nothing about it."""
    if "meeting_point" in body and body["meeting_point"] is None:
        raise bad_request("The meeting point must be written as text.", "meeting_point_not_text")
    value = text(body, "meeting_point", "meeting point", required=False)
    if value is not None and (len(value) > 200 or "\n" in value or "\r" in value):
        raise bad_request("The meeting point must be one line of at most 200 characters.", "meeting_point_bad")
    return value


def needs_at_least(body: dict):
    """The people a trip needs: a whole number of 1 or more, None for no number, or MISSING."""
    if "needs_at_least" not in body:
        return MISSING
    value = body["needs_at_least"]
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise bad_request("The number of people needed must be a whole number of 1 or more, or null.",
                          "needs_at_least_bad")
    return value


def decide_by(body: dict):
    """The day to decide by as YYYY-MM-DD, None for none, or MISSING when not given."""
    if "decide_by" not in body:
        return MISSING
    from .meal_input import day
    return day(body["decide_by"], "day to decide by")


def cancel_if_short(body: dict):
    if "cancel_if_short" not in body:
        return MISSING
    if not isinstance(body["cancel_if_short"], bool):
        raise bad_request("Whether to cancel a short trip must be true or false.", "cancel_if_short_bad")
    return body["cancel_if_short"]


def leader_extra(body: dict):
    if "leader_extra" not in body:
        return MISSING
    if not isinstance(body["leader_extra"], bool):
        raise bad_request("Whether the leader is on top of the places must be true or false.", "leader_extra_bad")
    return body["leader_extra"]


def deposit_by(body: dict):
    """The last day to pay the deposit as YYYY-MM-DD, None for none, or MISSING when not given."""
    if "deposit_by" not in body:
        return MISSING
    from .meal_input import day
    return day(body["deposit_by"], "last day for the deposit")


def opens_on(body: dict):
    """The first day members may sign up as YYYY-MM-DD, None for none, or MISSING when not given."""
    if "opens_on" not in body:
        return MISSING
    from .meal_input import day
    return day(body["opens_on"], "day sign-ups open")
