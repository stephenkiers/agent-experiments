"""Reading a time away: days written as YYYY-MM-DD. Needs nothing else of the club, so records can use it."""

from __future__ import annotations

import re
from datetime import date

_DAY = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


def read_day(value: object) -> date | None:
    if isinstance(value, str) and _DAY.fullmatch(value):
        try:
            return date.fromisoformat(value)
        except ValueError:
            return None
    return None


def read_saved(value: object) -> list[dict]:
    """Times away as saved or exported; an older record has none. Raises ValueError if they are not right."""
    if value is None:
        return []
    if not isinstance(value, list):
        raise ValueError("away must be a list")
    found = []
    for item in value:
        first = read_day(item.get("from")) if isinstance(item, dict) else None
        last = read_day(item.get("to")) if isinstance(item, dict) else None
        if first is None or last is None or last < first:
            raise ValueError(f"bad time away {item!r}")
        found.append({"from": first.isoformat(), "to": last.isoformat()})
    return found
