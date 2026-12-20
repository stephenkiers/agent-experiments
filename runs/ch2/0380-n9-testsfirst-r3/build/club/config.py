"""DATA_DIR/config.json: the numbers the committee argues about. Read once, at start."""
import json
import math
import os
from zoneinfo import ZoneInfo


class ConfigError(Exception):
    pass


DEFAULTS = {
    "timezone": "Europe/London",
    "club_contact": "",
    "late_window_hours": 24,
    "reminder_days": 2,
    "reminder_hour": 9,
    "guest_limit": 1,
    "signup_closes_hours": 0,
    "login_link_days": 7,
    "session_days": 90,
    "login_links_per_hour": 3,
    "mail_retry_minutes": 5,
    "mail_retry_hours": 24,
}

# Smallest and largest value of each whole-number setting.
RANGES = {
    "late_window_hours": (0, 8760),
    "reminder_days": (0, 365),
    "reminder_hour": (0, 23),
    "guest_limit": (0, 1),
    "login_link_days": (1, 3650),
    "session_days": (1, 3650),
    "login_links_per_hour": (1, 1000),
    "mail_retry_minutes": (1, 10000),
    "mail_retry_hours": (1, 10000),
}


def load(data_dir):
    path = os.path.join(data_dir, "config.json")
    if not os.path.exists(path):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(DEFAULTS, f, indent=2)
    try:
        with open(path, encoding="utf-8-sig") as f:
            given = json.load(f)
    except ValueError as error:
        raise ConfigError(f"{path} is not valid JSON: {error}")
    if not isinstance(given, dict):
        raise ConfigError(f"{path} must hold a JSON object")
    unknown = sorted(set(given) - set(DEFAULTS))
    if unknown:
        raise ConfigError(f"{path} has unknown settings: {', '.join(unknown)}")
    config = {**DEFAULTS, **given}
    for name, (low, high) in RANGES.items():
        value = config[name]
        if type(value) is not int or not low <= value <= high:
            raise ConfigError(f"{path}: {name} must be a whole number from {low} to {high}")
    closes = config["signup_closes_hours"]  # part hours are allowed, unlike the ones above
    if (type(closes) not in (int, float) or closes < 0
            or (type(closes) is float and not math.isfinite(closes))):
        raise ConfigError(f"{path}: signup_closes_hours must be a number, 0 or more")
    if not isinstance(config["club_contact"], str):
        raise ConfigError(f"{path}: club_contact must be an email address or empty")
    try:
        ZoneInfo(config["timezone"])
    except Exception:
        raise ConfigError(f"{path}: timezone {config['timezone']!r} is not a known time zone")
    return config
