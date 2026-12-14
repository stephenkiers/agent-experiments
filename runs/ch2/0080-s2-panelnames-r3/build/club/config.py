"""Settings in DATA_DIR/config.json. Read once at start-up."""
import json
import os
from zoneinfo import ZoneInfo

DEFAULTS = {
    "timezone": "Europe/London",
    "club_contact": "",  # empty: the first organiser's address
    "late_window_hours": 24,
    "reminder_days": 2,
    "reminder_hour": 9,
    "guest_limit": 1,
    "login_link_days": 7,
    "session_days": 90,
    "login_links_per_hour": 3,
    "mail_retry_minutes": 5,
    "mail_retry_hours": 24,
}

# Smallest and largest value allowed for each whole-number setting.
RANGES = {
    "late_window_hours": (0, 8760),
    "reminder_days": (0, 365),
    "reminder_hour": (0, 23),
    "guest_limit": (0, 1),
    "login_link_days": (1, 3650),
    "session_days": (1, 3650),
    "login_links_per_hour": (1, 10000),
    "mail_retry_minutes": (1, 10000),
    "mail_retry_hours": (1, 10000),
}


class ConfigError(Exception):
    pass


class Config:
    def __init__(self, values):
        self.__dict__.update(values)
        self.zone = ZoneInfo(values["timezone"])


def load(data_dir):
    path = os.path.join(data_dir, "config.json")
    if not os.path.exists(path):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(DEFAULTS, f, indent=2)
            f.write("\n")
    try:
        with open(path, encoding="utf-8-sig") as f:
            given = json.load(f)
    except (OSError, ValueError) as e:
        raise ConfigError(f"{path} cannot be read: {e}") from e
    if not isinstance(given, dict):
        raise ConfigError(f"{path} must contain a JSON object.")
    unknown = sorted(set(given) - set(DEFAULTS))
    if unknown:
        raise ConfigError(f"{path} has unknown settings: {', '.join(unknown)}")
    values = {**DEFAULTS, **given}
    for key, (low, high) in RANGES.items():
        if type(values[key]) is not int or not low <= values[key] <= high:
            raise ConfigError(f"{path}: {key} must be a whole number from {low} to {high}.")
    if not isinstance(values["club_contact"], str):
        raise ConfigError(f"{path}: club_contact must be an email address or empty.")
    try:
        ZoneInfo(values["timezone"])
    except Exception as e:
        raise ConfigError(f"{path}: timezone {values['timezone']!r} is not a known time zone.") from e
    return Config(values)
