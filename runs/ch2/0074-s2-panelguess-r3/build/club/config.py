"""Club settings, kept in DATA_DIR/config.json and read once at start."""

import json
import os
import zoneinfo

DEFAULTS = {
    "timezone": "Europe/London",
    "club_contact": "",          # replies go here if a trip has no contacts
    "late_window_hours": 24,     # freed places are first-to-accept inside this
    "claim_hours": 24,           # how long a single-place offer is held
    "reminder_days": 2,
    "reminder_hour": 9,          # club time
    "max_guests": 1,             # 0 or 1
    "login_links_per_hour": 3,
    "login_link_days": 7,
    "session_days": 90,
}

RANGES = {
    "late_window_hours": (0, 24 * 30),
    "claim_hours": (1, 24 * 30),
    "reminder_days": (0, 60),
    "reminder_hour": (0, 23),
    "max_guests": (0, 1),
    "login_links_per_hour": (1, 100),
    "login_link_days": (1, 365),
    "session_days": (1, 3650),
}


class ConfigError(Exception):
    pass


def load(data_dir):
    """Return the settings, creating the file with the usual values if absent."""
    path = os.path.join(data_dir, "config.json")
    if not os.path.exists(path):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(DEFAULTS, f, indent=2)
            f.write("\n")
    try:
        with open(path, encoding="utf-8") as f:
            given = json.load(f)
    except (OSError, ValueError) as error:
        raise ConfigError(f"cannot read {path}: {error}")
    if not isinstance(given, dict):
        raise ConfigError(f"{path} must hold a JSON object")
    unknown = sorted(set(given) - set(DEFAULTS))
    if unknown:
        raise ConfigError(f"unknown setting(s) in {path}: {', '.join(unknown)}")

    settings = {**DEFAULTS, **given}
    for key, (low, high) in RANGES.items():
        value = settings[key]
        if type(value) is not int or not low <= value <= high:
            raise ConfigError(f"{key} must be a whole number from {low} to {high}")
    contact = settings["club_contact"]
    if not isinstance(contact, str) or (contact and "@" not in contact):
        raise ConfigError("club_contact must be an email address or empty")
    try:
        zoneinfo.ZoneInfo(settings["timezone"])
    except Exception:
        raise ConfigError(f"timezone {settings['timezone']!r} is not a known time zone")
    return settings
