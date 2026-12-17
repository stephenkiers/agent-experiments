"""Reading the values in a request body, refusing in plain words when one is wrong."""

from __future__ import annotations

import re
from datetime import datetime
from decimal import Decimal

from .clock import read_time
from .refusals import bad_request

MISSING = object()

MOST_PENCE = 100_000_00  # £100,000: far beyond any trip, so a bigger figure is a slip
# "12", "12.5", "£1,234.56", ".50"; commas only between groups of three figures
_POUNDS = re.compile(r"£?\s*((?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]{0,2})?|\.[0-9]{1,2})")
_PENCE = re.compile(r"([0-9]+)\s*p")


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


def money(body: dict, key: str, label: str, required: bool = True) -> int | None:
    """An amount as a person would type it, in pounds (or "50p"), returned in whole pence."""
    value = body.get(key, MISSING)
    if value is MISSING or value is None:
        if required:
            raise bad_request(f"Please give the {label}.", f"{key}_required")
        return None
    pence = _read_pence(value)
    if pence is None:
        raise bad_request(f"The {label} must be a sum of money such as 12.50.", f"{key}_bad")
    if not 0 < pence <= MOST_PENCE:
        raise bad_request(f"The {label} must be more than nothing and no more than £100,000.", f"{key}_bad")
    return int(pence)


def _read_pence(value: object) -> Decimal | None:
    """The value in pence, or None when it is not a sum of money with whole pence."""
    if isinstance(value, str):
        written = value.strip()
        if found := _PENCE.fullmatch(written):
            return Decimal(found[1])
        found = _POUNDS.fullmatch(written)
        if not found:
            return None
        pounds = Decimal(found[1].replace(",", ""))
    elif isinstance(value, (int, float)) and not isinstance(value, bool):
        pounds = Decimal(str(value))  # str() gives the figure as typed, not the float's binary tail
    else:
        return None
    if not pounds.is_finite():
        return None
    if abs(pounds) > MOST_PENCE:  # too big either way; do no arithmetic on a vast figure
        return pounds
    pence = pounds * 100
    return pence if pence == pence.to_integral_value() else None
