"""Club settings, read once at start from DATA_DIR/config.json."""
import json
import math
import os
import re
from zoneinfo import ZoneInfo

EMAIL_RE = re.compile(r"[^@\s,;<>\"]+@[^@\s,;<>\"]+\.[^@\s,;<>\"]+")

DEFAULTS = {
    "timezone": "Europe/London",
    "late_window_hours": 24,
    "reminder_days": 2,
    "reminder_hour": 9,
    "empty_place_alert_hours": 6,
    "contact_notice_days": 2,
    "guest_limit": 1,
    "login_link_days": 7,
    "session_days": 90,
    "login_links_per_hour": 3,
    "mail_retry_hours": 24,
    "club_contact": None,
    "signup_closes_hours": 0,
}

# Inclusive (lowest, highest) for each whole-number setting.
RANGES = {
    "late_window_hours": (0, 8760),
    "reminder_days": (0, 365),
    "reminder_hour": (0, 23),
    "empty_place_alert_hours": (0, 8760),
    "contact_notice_days": (0, 365),
    "guest_limit": (0, 1),  # the API names one guest, so no more than one
    "login_link_days": (1, 3650),
    "session_days": (1, 3650),
    "login_links_per_hour": (1, 1000),
    "mail_retry_hours": (0, 8760),
}


class ConfigError(Exception):
    pass


def load(data_dir):
    """Return the settings, writing the file with the defaults if there is none."""
    path = os.path.join(data_dir, "config.json")
    if not os.path.exists(path):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(DEFAULTS, f, indent=2)
            f.write("\n")
    try:
        with open(path, encoding="utf-8") as f:
            given = json.load(f)
    except (OSError, ValueError) as e:
        raise ConfigError(f"{path} could not be read: {e}")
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
    # Any number, not only a whole one. JSON as Python reads it also allows NaN and Infinity.
    closes = config["signup_closes_hours"]
    if (type(closes) not in (int, float) or (type(closes) is float and not math.isfinite(closes))
            or closes < 0):
        raise ConfigError(f"{path}: signup_closes_hours must be a number, 0 or more")
    try:
        config["tz"] = ZoneInfo(config["timezone"])
    except Exception:
        raise ConfigError(f"{path}: timezone {config['timezone']!r} is not a known time zone")
    contact = config["club_contact"]
    if contact is not None and not (isinstance(contact, str) and EMAIL_RE.fullmatch(contact)):
        raise ConfigError(f"{path}: club_contact must be an email address or null")
    return config
