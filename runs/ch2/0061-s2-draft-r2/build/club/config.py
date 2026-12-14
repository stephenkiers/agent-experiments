"""Settings, read once at start-up from DATA_DIR/config.json."""
import json
import os
from dataclasses import dataclass
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


@dataclass(frozen=True)
class Config:
    timezone: ZoneInfo
    late_window_hours: float
    reminder_days: int
    reminder_hour: int
    empty_place_alert_hours: float
    club_contact: str  # empty means "use the first organiser's address"


DEFAULTS = {
    "timezone": "Europe/London",
    "late_window_hours": 24,
    "reminder_days": 2,
    "reminder_hour": 9,
    "empty_place_alert_hours": 6,
    "club_contact": "",
}


def load(data_dir):
    path = os.path.join(data_dir, "config.json")
    values = dict(DEFAULTS)
    if os.path.exists(path):
        with open(path, encoding="utf-8") as file:
            given = json.load(file)
        if not isinstance(given, dict):
            raise ValueError("config.json must contain a JSON object")
        unknown = set(given) - set(DEFAULTS)
        if unknown:  # most likely a typing mistake, so say so
            raise ValueError(f"unknown setting(s) in config.json: {', '.join(sorted(unknown))}")
        values.update(given)

    for name in ("late_window_hours", "empty_place_alert_hours"):
        if type(values[name]) not in (int, float) or values[name] < 0:
            raise ValueError(f"{name} must be a number, 0 or more")
    if type(values["reminder_days"]) is not int or values["reminder_days"] < 0:
        raise ValueError("reminder_days must be a whole number, 0 or more")
    if type(values["reminder_hour"]) is not int or not 0 <= values["reminder_hour"] <= 23:
        raise ValueError("reminder_hour must be a whole number from 0 to 23")
    if not isinstance(values["club_contact"], str):
        raise ValueError("club_contact must be an email address")
    try:
        values["timezone"] = ZoneInfo(values["timezone"])
    except (ZoneInfoNotFoundError, TypeError, ValueError):
        raise ValueError(f"unknown timezone {values['timezone']!r}") from None
    return Config(**values)
