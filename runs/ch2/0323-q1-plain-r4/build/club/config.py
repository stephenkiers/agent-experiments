"""The club's own values, read once at start from DATA_DIR/config.json."""

import json
import os
from dataclasses import dataclass, fields
from zoneinfo import ZoneInfo

from .errors import SetupError


@dataclass
class Config:
    club_name: str = "Walking Club"
    timezone: str = "Europe/London"
    reminder_days: int = 2
    reminder_hour: int = 9
    late_window_hours: float = 24
    guest_limit: int = 1
    empty_place_alert_hours: float = 6
    claim_hours: float = 24
    club_contact: str = ""
    signup_closes_hours: float = 0

    @property
    def zone(self):
        return ZoneInfo(self.timezone)


def _whole(low, high):
    return lambda v: type(v) is int and low <= v <= high


def _hours(v):
    return type(v) in (int, float) and 0 <= v <= 100_000


def _text(v):
    return isinstance(v, str) and bool(v.strip())


_RULES = {
    "club_name": _text,
    "timezone": _text,
    "reminder_days": _whole(0, 3650),
    "reminder_hour": _whole(0, 23),
    "late_window_hours": _hours,
    "guest_limit": _whole(0, 20),
    "empty_place_alert_hours": _hours,
    "claim_hours": lambda v: _hours(v) and v > 0,
    "signup_closes_hours": _hours,
    "club_contact": lambda v: _text(v) and "@" in v,
}


def load_config(data_dir, default_contact):
    path = os.path.join(data_dir, "config.json")
    values = {}
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8-sig") as handle:
                values = json.load(handle)
        except (OSError, ValueError) as error:
            raise SetupError(f"config.json cannot be read ({error}).")
        if not isinstance(values, dict):
            raise SetupError("config.json must hold a JSON object.")
    unknown = set(values) - {f.name for f in fields(Config)}
    if unknown:
        raise SetupError(f"config.json has unknown settings: {', '.join(sorted(unknown))}.")
    for key, value in values.items():
        if not _RULES[key](value):
            raise SetupError(f"config.json has a bad value for {key}: {value!r}.")
    config = Config(**values)
    try:
        config.zone
    except Exception:
        raise SetupError(f"config.json names an unknown time zone: {config.timezone!r}.")
    config.club_contact = config.club_contact or default_contact
    return config
