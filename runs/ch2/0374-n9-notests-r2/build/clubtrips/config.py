"""The club's settings, kept in DATA_DIR/config.json and read once at start."""
import json
import os
from zoneinfo import ZoneInfo

DEFAULTS = {
    "late_window_hours": 24,
    "reminder_days": 2,
    "reminder_hour": 9,
    "timezone": "Europe/London",
    "club_contact": None,
    "login_link_days": 7,
    "session_days": 90,
    "login_links_per_hour": 3,
    "guest_limit": 1,
    "contact_notice_days": 2,
    "empty_place_alert_hours": 6,
    "mail_retry_hours": 24,
    "signup_closes_hours": 0,
}

# Smallest and largest value allowed for each whole-number setting.
RANGES = {
    "late_window_hours": (0, 8760),
    "reminder_days": (0, 365),
    "reminder_hour": (0, 23),
    "login_link_days": (1, 3650),
    "session_days": (1, 3650),
    "login_links_per_hour": (1, 1000),
    "guest_limit": (0, 1),
    "contact_notice_days": (0, 365),
    "empty_place_alert_hours": (0, 8760),
    "mail_retry_hours": (0, 8760),
}


class ConfigError(Exception):
    pass


def load(data_dir):
    """Return the settings, creating the file with the agreed values if there is none."""
    path = os.path.join(data_dir, "config.json")
    if not os.path.exists(path):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(DEFAULTS, f, indent=2)
            f.write("\n")
    try:
        with open(path, encoding="utf-8-sig") as f:
            given = json.load(f)
    except (OSError, ValueError) as e:
        raise ConfigError(f"{path} cannot be read as JSON: {e}")
    if not isinstance(given, dict):
        raise ConfigError(f"{path} must contain a JSON object")

    unknown = sorted(set(given) - set(DEFAULTS))
    if unknown:
        raise ConfigError(f"{path} has unknown settings: {', '.join(unknown)}")
    settings = {**DEFAULTS, **given}

    for name, (low, high) in RANGES.items():
        value = settings[name]
        if type(value) is not int or not low <= value <= high:
            raise ConfigError(f"{path}: {name} must be a whole number from {low} to {high}")
    closes = settings["signup_closes_hours"]
    # JSON allows NaN and Infinity here; neither is a number of hours.
    if type(closes) not in (int, float) or not 0 <= closes < float("inf"):
        raise ConfigError(f"{path}: signup_closes_hours must be a number, 0 or more")
    contact = settings["club_contact"]
    if contact is not None and not (isinstance(contact, str) and "@" in contact):
        raise ConfigError(f"{path}: club_contact must be an email address or null")
    try:
        settings["zone"] = ZoneInfo(settings["timezone"])
    except Exception:
        raise ConfigError(f"{path}: timezone {settings['timezone']!r} is not a known time zone")
    return settings
