"""The club's settings, kept in DATA_DIR/config.json and read once at start."""

import json
import math
import re
from zoneinfo import ZoneInfo

EMAIL_PATTERN = re.compile(r"^[^@\s<>,;\"]+@[^@\s<>,;\"]+\.[^@\s<>,;\"]+$")

DEFAULTS = {
    "timezone": "Europe/London",
    "club_contact": None,
    "late_window_hours": 24,
    "empty_place_alert_hours": 6,
    "contact_notice_days": 2,
    "reminder_days": 2,
    "reminder_hour": 9,
    "guest_limit": 1,
    "login_link_days": 7,
    "session_days": 90,
    "login_links_per_hour": 3,
    "mail_retry_hours": 24,
    "signup_closes_hours": 0,
}

# Smallest and largest value of each whole-number setting.
RANGES = {
    "late_window_hours": (0, 8760),
    "empty_place_alert_hours": (0, 8760),
    "contact_notice_days": (0, 365),
    "reminder_days": (0, 365),
    "reminder_hour": (0, 23),
    "guest_limit": (0, 1),
    "login_link_days": (1, 3650),
    "session_days": (1, 3650),
    "login_links_per_hour": (1, 1000),
    "mail_retry_hours": (0, 8760),
}


class ConfigError(Exception):
    pass


def load(data_dir):
    """Read the settings, writing the file with the defaults if there is none."""
    path = data_dir / "config.json"
    if not path.exists():
        path.write_text(json.dumps(DEFAULTS, indent=2) + "\n", encoding="utf-8")
    try:
        given = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise ConfigError(f"{path} is not valid JSON: {error}") from error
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
    # JSON as Python reads it allows NaN and Infinity, which are not numbers of hours.
    if (type(closes) not in (int, float) or closes < 0
            or (type(closes) is float and not math.isfinite(closes))):
        raise ConfigError(f"{path}: signup_closes_hours must be a number, 0 or more")
    contact = settings["club_contact"]
    if contact is not None and not (isinstance(contact, str) and EMAIL_PATTERN.match(contact)):
        raise ConfigError(f"{path}: club_contact must be an email address or null")
    try:
        settings["zone"] = ZoneInfo(settings["timezone"])
    except Exception as error:
        raise ConfigError(f"{path}: timezone {settings['timezone']!r} is not known") from error
    return settings
