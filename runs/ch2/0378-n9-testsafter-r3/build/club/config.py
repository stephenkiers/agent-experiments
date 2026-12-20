"""The club's settings, in DATA_DIR/config.json. Read once, at startup."""
import json
import math
import os
from zoneinfo import ZoneInfo

DEFAULTS = {
    "timezone": "Europe/London",
    "club_contact": "",  # empty means the first organiser
    "late_window_hours": 24,
    "signup_closes_hours": 0,  # 0 means open until the trip starts
    "reminder_days": 2,
    "reminder_hour": 9,
    "guest_limit": 1,
    "login_link_days": 7,
    "session_days": 90,
    "login_links_per_hour": 3,
    "mail_retry_minutes": 5,
    "mail_retry_hours": 24,
}

# Allowed range of each whole-number setting.
RANGES = {
    "late_window_hours": (0, 8760),
    "reminder_days": (0, 365),
    "reminder_hour": (0, 23),
    "guest_limit": (0, 1),
    "login_link_days": (1, 3650),
    "session_days": (1, 3650),
    "login_links_per_hour": (1, 1000),
    "mail_retry_minutes": (1, 10080),
    "mail_retry_hours": (1, 8760),
}


class ConfigError(Exception):
    pass


def load(data_dir):
    """Returns the settings, writing the file with the usual values if there is none."""
    path = os.path.join(data_dir, "config.json")
    if not os.path.exists(path):
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(DEFAULTS, handle, indent=2)
    try:
        with open(path, encoding="utf-8-sig") as handle:
            given = json.load(handle)
    except (OSError, ValueError) as error:
        raise ConfigError(f"{path} cannot be read: {error}") from error
    if not isinstance(given, dict):
        raise ConfigError(f"{path} must contain a JSON object")
    unknown = sorted(set(given) - set(DEFAULTS))
    if unknown:
        raise ConfigError(f"{path} has unknown settings: {', '.join(unknown)}")
    settings = {**DEFAULTS, **given}
    for key, (low, high) in RANGES.items():
        value = settings[key]
        if type(value) is not int or not low <= value <= high:
            raise ConfigError(f"{path}: {key} must be a whole number from {low} to {high}")
    closes = settings["signup_closes_hours"]
    # JSON as Python reads it also allows NaN and Infinity.
    if type(closes) not in (int, float) or not 0 <= closes < math.inf:
        raise ConfigError(f"{path}: signup_closes_hours must be a number, 0 or more")
    if not isinstance(settings["club_contact"], str):
        raise ConfigError(f"{path}: club_contact must be an email address or empty")
    try:
        settings["zone"] = ZoneInfo(settings["timezone"])
    except Exception as error:
        raise ConfigError(f"{path}: unknown timezone {settings['timezone']!r}") from error
    return settings
