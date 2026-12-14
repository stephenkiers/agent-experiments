"""The committee's numbers, kept in DATA_DIR/config.json."""
import json
import os
from zoneinfo import ZoneInfo

from .text import clean_email


class ConfigError(Exception):
    pass


DEFAULTS = {
    "timezone": "Europe/London",
    "club_contact": None,
    "late_window_hours": 24,
    "empty_place_alert_hours": 6,
    "reminder_days": 2,
    "reminder_hour": 9,
    "contact_notice_days": 2,
    "guest_limit": 1,
    "login_link_days": 7,
    "session_days": 90,
    "login_links_per_hour": 3,
    "mail_retry_hours": 24,
}

# Allowed range (lowest, highest) of each whole-number setting.
RANGES = {
    "late_window_hours": (0, 24 * 365),
    "empty_place_alert_hours": (0, 24 * 365),
    "reminder_days": (0, 365),
    "reminder_hour": (0, 23),
    "contact_notice_days": (0, 365),
    "guest_limit": (0, 1),
    "login_link_days": (1, 3650),
    "session_days": (1, 3650),
    "login_links_per_hour": (1, 1000),
    "mail_retry_hours": (0, 24 * 365),
}


class Config:
    def __init__(self, values):
        self.__dict__.update(values)
        self.zone = ZoneInfo(values["timezone"])


def load(data_dir):
    """Read the settings, creating the file with the defaults on first start."""
    path = os.path.join(data_dir, "config.json")
    if not os.path.exists(path):
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(DEFAULTS, handle, indent=2)
            handle.write("\n")
    try:
        with open(path, encoding="utf-8") as handle:
            given = json.load(handle)
    except (OSError, ValueError) as error:
        raise ConfigError(f"{path} cannot be read as JSON: {error}") from error
    if not isinstance(given, dict):
        raise ConfigError(f"{path} must contain a JSON object")

    unknown = sorted(set(given) - set(DEFAULTS))
    if unknown:
        raise ConfigError(f"{path} has unknown settings: {', '.join(unknown)}")
    values = {**DEFAULTS, **given}

    for key, (low, high) in RANGES.items():
        value = values[key]
        if type(value) is not int or not low <= value <= high:
            raise ConfigError(f"{path}: {key} must be a whole number from {low} to {high}")
    try:
        ZoneInfo(values["timezone"])
    except Exception as error:
        raise ConfigError(f"{path}: timezone {values['timezone']!r} is not known") from error
    if values["club_contact"] is not None:
        values["club_contact"] = clean_email(values["club_contact"])
        if values["club_contact"] is None:
            raise ConfigError(f"{path}: club_contact must be an email address or null")
    return Config(values)
