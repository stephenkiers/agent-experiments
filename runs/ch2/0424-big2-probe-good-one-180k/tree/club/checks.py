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


def one_line(body: dict, key: str, label: str, limit: int) -> str | None:
    """Optional one-line text of at most `limit` characters; an empty text is ''. None if absent."""
    value = text(body, key, label, required=False)
    if value is None:
        return None
    if len(value) > limit or "\n" in value or "\r" in value:
        raise bad_request(f"The {label} must be one line of at most {limit} characters.", f"{key}_bad")
    return value


def emergency_contact(body: dict) -> dict:
    """{"name", "phone"}: each text of 1 to 100 characters once trimmed."""
    found = {}
    for key, label in (("name", "name"), ("phone", "phone number")):
        value = body.get(key)
        if not isinstance(value, str) or not 1 <= len(value.strip()) <= 100:
            raise bad_request(f"The emergency contact's {label} must be text of 1 to 100 characters.",
                              f"emergency_{key}_bad")
        found[key] = value.strip()
    return found


GRADES = ("easy", "moderate", "hard")


def grade(body: dict) -> str | None:
    """`easy`, `moderate`, `hard` or null."""
    value = body.get("grade")
    if value is not None and (not isinstance(value, str) or value not in GRADES):
        raise bad_request("The grade must be easy, moderate or hard.", "grade_bad")
    return value


def distance_km(body: dict) -> float | int | None:
    """A number above 0 and up to 100 with at most one figure after the point; never text."""
    value = body.get("distance_km")
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 < value <= 100 \
            or round(value * 10) / 10 != value:
        raise bad_request("The distance must be a number of km above 0 and up to 100, with at most "
                          "one figure after the point.", "distance_bad")
    return int(value) if value == int(value) else value


def kit(body: dict) -> list[dict] | None:
    """The club kit on a trip: a list of {"name", "count"}; None when the body has no `kit`."""
    if "kit" not in body:
        return None
    value = body["kit"]
    if not isinstance(value, list):
        raise bad_request("The kit must be a list of items with a name and a count.", "kit_bad")
    items, seen = [], set()
    for entry in value:
        if not isinstance(entry, dict):
            raise bad_request("Each kit item needs a name and a count.", "kit_bad")
        name, count = entry.get("name"), entry.get("count")
        if not isinstance(name, str) or not 1 <= len(name.strip()) <= 60 or "\n" in name or "\r" in name:
            raise bad_request("A kit item's name must be one line of 1 to 60 characters.", "kit_name_bad")
        if isinstance(count, bool) or not isinstance(count, int) or count < 1:
            raise bad_request("A kit item's count must be a whole number of at least 1.", "kit_count_bad")
        key = name.strip().lower()
        if key in seen:
            raise bad_request("Each kit item can be listed only once.", "kit_duplicate")
        seen.add(key)
        items.append({"name": name.strip(), "count": count})
    return items


def second_email(body: dict) -> str | None:
    """A second address for mail; null means none."""
    value = body.get("second_email")
    if value is None:
        return None
    if not isinstance(value, str) or "@" not in value.strip() or " " in value.strip():
        raise bad_request("Please give the second email address as an address, or null for none.",
                          "second_email_bad")
    return value.strip()


def own_copies(body: dict) -> bool:
    value = body.get("own_copies")
    if not isinstance(value, bool):
        raise bad_request("Please give own_copies as true or false.", "own_copies_bad")
    return value


def known_as(body: dict) -> str | None:
    """One word of up to 30 characters; null or an empty text means none."""
    value = body.get("known_as")
    if value is None:
        return None
    if not isinstance(value, str):
        raise bad_request("The name the member is known as must be written as text.", "known_as_not_text")
    value = value.strip()
    if len(value) > 30 or len(value.split()) > 1:
        raise bad_request("The name the member is known as must be one word of at most 30 characters.",
                          "known_as_bad")
    return value or None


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


def places_kept(body: dict) -> int | None:
    """The places kept back, when given: a whole number of 0 or more. None when not given."""
    if "places_kept" not in body:
        return None
    value = body["places_kept"]
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise bad_request("The places kept back must be a whole number of zero or more.", "places_kept_bad")
    return value


def duties(body: dict) -> list[dict] | None:
    """The duties on a trip: a list of {"name", "people"}; None when the body has no `duties`."""
    if "duties" not in body:
        return None
    value = body["duties"]
    if not isinstance(value, list):
        raise bad_request("The duties must be a list of items with a name and a number of people.", "duties_bad")
    items, seen = [], set()
    for entry in value:
        if not isinstance(entry, dict):
            raise bad_request("Each duty needs a name and a number of people.", "duties_bad")
        name, people = entry.get("name"), entry.get("people")
        if not isinstance(name, str) or not 1 <= len(name.strip()) <= 60 or "\n" in name or "\r" in name:
            raise bad_request("A duty's name must be one line of 1 to 60 characters.", "duty_name_bad")
        if isinstance(people, bool) or not isinstance(people, int) or people < 1:
            raise bad_request("The people a duty wants must be a whole number of at least 1.", "duty_people_bad")
        if name.strip().lower() in seen:
            raise bad_request("Each duty can be listed only once.", "duty_duplicate")
        seen.add(name.strip().lower())
        items.append({"name": name.strip(), "people": people})
    return items


def days(body: dict) -> int | None:
    """How many days the trip lasts, when given: a whole number from 1 to 30. None when not given."""
    if "days" not in body:
        return None
    value = body["days"]
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= 30:
        raise bad_request("The days must be a whole number from 1 to 30.", "days_bad")
    return value


def needs_trips(body: dict) -> int | None:
    """The walks a member must have done, when given: a whole number of 0 or more. None when not given."""
    if "needs_trips" not in body:
        return None
    value = body["needs_trips"]
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise bad_request("The walks needed must be a whole number of zero or more.", "needs_trips_bad")
    return value


def needs_trips_grade(body: dict) -> str | None:
    """`easy`, `moderate`, `hard` or null."""
    value = body.get("needs_trips_grade")
    if value is not None and (not isinstance(value, str) or value not in GRADES):
        raise bad_request("The grade of the walks needed must be easy, moderate or hard, or null.",
                          "needs_trips_grade_bad")
    return value


def needs_at_least(body: dict) -> int | None:
    """How many people the trip needs: a whole number of 1 or more, or null."""
    value = body.get("needs_at_least")
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise bad_request("The number of people needed must be a whole number of 1 or more, or null.",
                          "needs_at_least_bad")
    return value


def decide_by(body: dict) -> str | None:
    """The day the trip is judged short or not, YYYY-MM-DD, or null."""
    value = body.get("decide_by")
    return None if value is None else calendar_date(value, "decide_by")


def cancel_if_short(body: dict) -> bool | None:
    """True or false when given (null is refused); None when not given."""
    if "cancel_if_short" not in body:
        return None
    value = body["cancel_if_short"]
    if not isinstance(value, bool):
        raise bad_request("cancel_if_short must be true or false.", "cancel_if_short_bad")
    return value


def leader_extra(body: dict) -> bool | None:
    """True or false when given (null is refused); None when not given."""
    if "leader_extra" not in body:
        return None
    value = body["leader_extra"]
    if not isinstance(value, bool):
        raise bad_request("leader_extra must be true or false.", "leader_extra_bad")
    return value


def repeat(body: dict) -> tuple[int, int]:
    """(every_days, times) of a `repeat`, or (0, 1) when the body has none."""
    if "repeat" not in body:
        return 0, 1
    value = body["repeat"]
    message = "repeat must give every_days (1 to 366) and times (2 to 52), both whole numbers."
    if not isinstance(value, dict) or set(value) != {"every_days", "times"}:
        raise bad_request(message, "repeat_bad")
    every, times = value["every_days"], value["times"]
    for number in (every, times):
        if isinstance(number, bool) or not isinstance(number, int):
            raise bad_request(message, "repeat_bad")
    if not 1 <= every <= 366 or not 2 <= times <= 52:
        raise bad_request(message, "repeat_bad")
    return every, times


def reserve_limit(body: dict) -> int | None:
    """The waiting-list limit given in a body: a whole number of 0 or more, or None for no limit."""
    value = body.get("reserve_limit")
    if value is None:
        return None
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


def zone_name(value: object, label: str = "time zone") -> str | None:
    """A time zone name such as Asia/Bishkek, or None for none."""
    from zoneinfo import ZoneInfo
    if value is None:
        return None
    if not isinstance(value, str):
        raise bad_request(f"The {label} must be a name such as Asia/Bishkek, or null.", "timezone_bad")
    try:
        ZoneInfo(value.strip())
    except Exception:
        raise bad_request(f"We do not know a {label} called {value.strip()}.", "timezone_bad")
    return value.strip()


def away(body: object) -> list[dict]:
    """The `away` of a call: up to 20 {"from", "to"} days, `to` not before `from`; sorted."""
    entries = body.get("away") if isinstance(body, dict) else None
    if not isinstance(entries, list) or len(entries) > 20:
        raise bad_request("Please give away as a list of up to 20 entries with a from and a to date.", "away_bad")
    found = []
    for entry in entries:
        if not isinstance(entry, dict):
            raise bad_request("Each time away needs a from and a to date.", "away_bad")
        first = calendar_date(entry.get("from"), "from date")
        last = calendar_date(entry.get("to"), "to date")
        if last < first:
            raise bad_request("A time away cannot end before it starts.", "away_bad")
        found.append({"from": first, "to": last})
    return sorted(found, key=lambda a: (a["from"], a["to"]))


def calendar_date(value: object, label: str = "date") -> str:
    """A real calendar day written YYYY-MM-DD, returned as written."""
    import re
    from datetime import date
    if isinstance(value, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", value.strip()):
        try:
            date.fromisoformat(value.strip())
            return value.strip()
        except ValueError:
            pass
    raise bad_request(f"The {label} must be a real day written like 2027-05-01.", f"{label.replace(' ', '_')}_bad")


def questions(body: dict) -> list[dict] | None:
    """Questions asked when people book: entries of text, choices, required and maybe an id.

    None when the body has no `questions`. Whether an id belongs to the trip is checked by the caller.
    """
    if "questions" not in body:
        return None
    value = body["questions"]
    if not isinstance(value, list) or len(value) > 10:
        raise bad_request("The questions must be a list of at most 10.", "questions_bad")
    found, ids = [], set()
    for entry in value:
        if not isinstance(entry, dict):
            raise bad_request("Each question needs a text, and may have choices and required.", "questions_bad")
        wording = entry.get("text")
        if not isinstance(wording, str) or not 1 <= len(wording.strip()) <= 200:
            raise bad_request("A question's text must be 1 to 200 characters.", "question_text_bad")
        choices = entry.get("choices")
        if choices is not None:
            if not isinstance(choices, list) or not 2 <= len(choices) <= 10 or any(
                    not isinstance(c, str) or not 1 <= len(c.strip()) <= 50 for c in choices):
                raise bad_request("A question's choices must be 2 to 10 texts of 1 to 50 characters, or null.",
                                  "question_choices_bad")
            choices = [c.strip() for c in choices]
            if len(set(choices)) != len(choices):
                raise bad_request("A question's choices must all be different.", "question_choices_bad")
        required = entry.get("required", False)
        if not isinstance(required, bool):
            raise bad_request("A question's required must be true or false.", "question_required_bad")
        number = entry.get("id")
        if number is not None:
            if isinstance(number, bool) or not isinstance(number, int):
                raise bad_request("A question's id must be a whole number.", "question_id_bad")
            if number in ids:
                raise bad_request("A question can be listed only once.", "question_id_bad")
            ids.add(number)
        found.append({"id": number, "text": wording.strip(), "choices": choices, "required": required})
    return found


def answers_by(body: dict) -> str | None:
    """The last day for answers, YYYY-MM-DD, or null; only call when the body has the key."""
    value = body.get("answers_by")
    if value is None:
        return None
    return calendar_date(value, "answers_by")


def deposit(body: dict) -> int | None:
    """A deposit for each person typed as a cost amount and above nothing, or null."""
    from .money import BadAmount, parse_amount
    value = body.get("deposit")
    if value is None:
        return None
    try:
        pence = parse_amount(value)
    except BadAmount as problem:
        raise bad_request(str(problem), "deposit_bad")
    if pence < 1:
        raise bad_request("The deposit must be more than nothing.", "deposit_bad")
    return pence


def budget(body: dict) -> int | None:
    """What the trip should cost each person, typed as a cost amount and above nothing, or null."""
    from .money import BadAmount, parse_amount
    value = body.get("budget")
    if value is None:
        return None
    try:
        pence = parse_amount(value)
    except BadAmount as problem:
        raise bad_request(str(problem), "budget_bad")
    if pence < 1:
        raise bad_request("The budget must be more than nothing.", "budget_bad")
    return pence


def opens_on(body: dict) -> str | None:
    """The first day for sign-ups, YYYY-MM-DD, or null."""
    value = body.get("opens_on")
    return None if value is None else calendar_date(value, "opens_on")


def deposit_by(body: dict) -> str | None:
    """The last day for the deposit, YYYY-MM-DD, or null."""
    value = body.get("deposit_by")
    return None if value is None else calendar_date(value, "deposit_by")
