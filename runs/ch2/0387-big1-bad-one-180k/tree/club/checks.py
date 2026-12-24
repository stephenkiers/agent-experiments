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


def time_zone(body: dict, key: str = "timezone") -> str | None:
    """A zone name such as Asia/Bishkek, or None for none."""
    from .zones import is_known_zone
    value = body.get(key)
    if value is None:
        return None
    if not isinstance(value, str):
        raise bad_request("The time zone must be a name such as Asia/Bishkek, or null for none.", f"{key}_bad")
    if not is_known_zone(value.strip()):
        raise bad_request("That is not a time zone we know. Please give a name such as Asia/Bishkek.", f"{key}_bad")
    return value.strip()


def meeting_point(body: dict) -> str | None:
    """One line of up to 200 characters; empty text clears it. None when the body does not say."""
    if "meeting_point" not in body:
        return None
    value = body["meeting_point"]
    if not isinstance(value, str):
        raise bad_request("The meeting point must be written as text.", "meeting_point_bad")
    value = value.strip()
    if "\n" in value or "\r" in value:
        raise bad_request("The meeting point must be one line.", "meeting_point_bad")
    if len(value) > 200:
        raise bad_request("The meeting point must be 200 characters or fewer.", "meeting_point_bad")
    return value


COST_CATEGORIES = ("travel", "food", "beds", "other")


def cost_category(value: object) -> str | None:
    """One of travel, food, beds or other; None for none."""
    if value is None:
        return None
    if not isinstance(value, str) or value not in COST_CATEGORIES:
        raise bad_request("The category must be one of travel, food, beds or other, or null for none.",
                          "category_bad")
    return value


def reserve_limit(body: dict) -> tuple[bool, int | None]:
    """(whether the body says, the limit): a whole number of 0 or more, or None for no limit."""
    if "reserve_limit" not in body:
        return False, None
    value = body["reserve_limit"]
    if value is None:
        return True, None
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise bad_request("The waiting-list limit must be a whole number of 0 or more, or null for no limit.",
                          "reserve_limit_bad")
    return True, value


def guest_diet(body: dict, known: set) -> str | None:
    """The guest's diet if the body gives one (null counts as not given), else None."""
    value = body.get("guest_diet")
    if value is None:
        return None
    if not isinstance(value, str) or value.strip().lower() not in known:
        raise bad_request("That guest diet is not one the club plans meals for.", "guest_diet_bad")
    return value.strip().lower()


def guest_allergies(body: dict) -> list[str] | None:
    """The guest's allergies as lower-case words if the body gives them, else None."""
    value = body.get("guest_allergies")
    if value is None:
        return None
    if not isinstance(value, list) or any(not isinstance(w, str) for w in value):
        raise bad_request("The guest's allergies must be a list of words.", "guest_allergies_bad")
    return list(dict.fromkeys(w.strip().lower() for w in value if w.strip()))


def pay_by(body: dict) -> str | None:
    """The date to pay by, "YYYY-MM-DD", or None when none was given."""
    import re
    from datetime import date
    given = body.get("pay_by")
    if given is None:
        return None
    if not isinstance(given, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", given):
        raise bad_request("The date to pay by must be a date like 2027-06-30.", "pay_by_bad")
    try:
        date.fromisoformat(given)
    except ValueError:
        raise bad_request("The date to pay by must be a real date like 2027-06-30.", "pay_by_bad")
    return given
