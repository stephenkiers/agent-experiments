"""Club settings, read once at start from DATA_DIR/config.json."""

import json
import logging
import os
from dataclasses import dataclass
from zoneinfo import ZoneInfo


class ConfigError(Exception):
    pass


@dataclass(frozen=True)
class Config:
    timezone: ZoneInfo
    reminder_days: int
    reminder_hour: int
    late_window_hours: int
    club_name: str
    club_contact: tuple  # email addresses


KNOWN_KEYS = {
    "timezone", "reminder_days", "reminder_hour",
    "late_window_hours", "club_name", "club_contact",
}


def load_config(data_dir, organiser_email):
    """Every key is optional.  A value that makes no sense stops the start-up."""
    path = os.path.join(data_dir, "config.json")
    raw = {}
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as handle:
                raw = json.load(handle)
        except (OSError, ValueError) as error:
            raise ConfigError(f"cannot read it ({error})") from error
        if not isinstance(raw, dict):
            raise ConfigError("it must be a JSON object")
    for key in sorted(set(raw) - KNOWN_KEYS):
        logging.warning("config.json: ignoring unknown setting %r", key)

    name = raw.get("timezone", "Europe/London")
    try:
        timezone = ZoneInfo(name)
    except Exception as error:
        raise ConfigError(f"unknown timezone {name!r}") from error

    contact = raw.get("club_contact", organiser_email)
    contacts = contact if isinstance(contact, list) else [contact]
    if not contacts or not all(isinstance(c, str) and c.strip() for c in contacts):
        raise ConfigError("club_contact must be an email address or a list of them")

    return Config(
        timezone=timezone,
        reminder_days=_whole_number(raw, "reminder_days", 2, 0, 365),
        reminder_hour=_whole_number(raw, "reminder_hour", 9, 0, 23),
        late_window_hours=_whole_number(raw, "late_window_hours", 24, 0, 24 * 365),
        club_name=str(raw.get("club_name", "Walking Club")),
        club_contact=tuple(c.strip() for c in contacts),
    )


def _whole_number(raw, key, default, low, high):
    value = raw.get(key, default)
    if type(value) is not int or not low <= value <= high:
        raise ConfigError(f"{key} must be a whole number from {low} to {high}")
    return value
