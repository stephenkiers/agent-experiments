"""Reading the values in a request body, refusing in plain words when one is wrong."""

from __future__ import annotations

import re
from datetime import datetime
from decimal import Decimal

from .clock import read_time
from .refusals import bad_request

MISSING = object()

LARGEST_AMOUNT_PENCE = 10_000_000  # £100,000: anything bigger is surely a slip of the finger
POUNDS = re.compile(r"(?:£\s*)?((?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]{0,2})?|\.[0-9]{1,2})")
PENCE = re.compile(r"([0-9]+)\s*p", re.IGNORECASE)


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


def amount(body: dict, key: str, label: str, required: bool = True) -> int | None:
    """Money as a person types it (12.5, "£1,200", "80p"), returned as whole pence."""
    value = body.get(key, MISSING)
    if value is MISSING or value is None:
        if required:
            raise bad_request(f"Please give the {label}.", f"{key}_required")
        return None
    pence = _pence(value)
    if pence is None:
        raise bad_request(f"The {label} must be a sum of money such as 12.50.", f"{key}_bad")
    if not 0 < pence <= LARGEST_AMOUNT_PENCE:
        raise bad_request(f"The {label} must be more than nothing and no more than £100,000.",
                          f"{key}_out_of_range")
    return int(pence)


def _pence(value: object) -> Decimal | None:
    """The value in pence, or None if it cannot be read as money to the nearest penny."""
    if isinstance(value, str):
        text = value.strip()
        in_pence = PENCE.fullmatch(text)
        if in_pence:
            return Decimal(in_pence[1])
        in_pounds = POUNDS.fullmatch(text)
        return Decimal(in_pounds[1].replace(",", "")) * 100 if in_pounds else None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = Decimal(str(value))
    if not number.is_finite():
        return None
    if abs(number) > LARGEST_AMOUNT_PENCE:
        return number  # already out of range, and too big to round
    return number * 100 if number == number.quantize(Decimal("0.01")) else None
