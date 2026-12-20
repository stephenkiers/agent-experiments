"""Reading the values in a request body, refusing in plain words when one is wrong."""

from __future__ import annotations

import re
from datetime import datetime

from .clock import read_time
from .refusals import bad_request

MISSING = object()
CURRENCY_SIGNS = ("£", "€", "$")
_AMOUNT = re.compile(r"(\d+)(?:[.,](\d{1,2}))?")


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


def member_number(body: dict, key: str, label: str) -> int:
    """A single member number, required."""
    value = body.get(key, MISSING)
    if value is MISSING or value is None:
        raise bad_request(f"Please give the {label}.", f"{key}_required")
    if isinstance(value, bool) or not isinstance(value, int):
        raise bad_request(f"The {label} must be given by their member number.", f"{key}_bad")
    return value


def words(body: dict, key: str, label: str) -> list[str]:
    """A list of words (allergies, allergens, addresses): trimmed, lower case, no repeats. Optional."""
    value = body.get(key, MISSING)
    if value is MISSING or value is None:
        return []
    if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
        raise bad_request(f"The {label} must be a list of words.", f"{key}_bad")
    result: list[str] = []
    for item in value:
        word = " ".join(item.split()).lower()
        if word and word not in result:
            result.append(word)
    return result


def money(body: dict, key: str, label: str, required: bool = True) -> int | None:
    """An amount of money as typed (B4), returned in whole pence. Refused in plain words if unclear."""
    value = body.get(key, MISSING)
    if value is MISSING or value is None:
        if required:
            raise bad_request(f"Please give the {label}.", f"{key}_required")
        return None
    if isinstance(value, bool):
        raise _amount_refused(label, key)
    if isinstance(value, int):
        pence = pence_from_text(str(value))
    elif isinstance(value, float):
        pence = pence_from_text(repr(value))
    elif isinstance(value, str):
        pence = pence_from_text(value)
    else:
        raise _amount_refused(label, key)
    if pence is None:
        raise _amount_refused(label, key)
    return pence


def pence_from_text(text_value: str) -> int | None:
    """'£12.50', '12,5', ' 3 ', '€4' -> pence. Anything else (three decimals, words, a thousands
    separator, a trailing point, two points, a minus sign) gives None."""
    typed = text_value.strip()
    for sign in CURRENCY_SIGNS:
        if typed.startswith(sign):
            typed = typed[len(sign):].strip()
            break
    else:
        for sign in CURRENCY_SIGNS:
            if typed.endswith(sign):
                typed = typed[:-len(sign)].strip()
                break
    found = _AMOUNT.fullmatch(typed)
    if not found:
        return None
    pounds = int(found.group(1))
    pence_part = found.group(2) or ""
    pence = int(pence_part.ljust(2, "0")) if pence_part else 0
    return pounds * 100 + pence


def _amount_refused(label: str, key: str):
    return bad_request(f"The {label} must be an amount of money such as 12.50.", f"{key}_bad")
