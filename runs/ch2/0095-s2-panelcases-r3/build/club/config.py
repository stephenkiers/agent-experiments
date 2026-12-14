"""Club settings from DATA_DIR/config.json. Read once, at start-up."""
import json
import os
from zoneinfo import ZoneInfo

from .validate import clean_email

DEFAULTS = {
    "timezone": "Europe/London",
    "late_window_hours": 24,
    "claim_hours": 24,
    "reminder_days": 2,
    "reminder_hour": 9,
    "guests_per_member": 1,
    "login_link_days": 7,
    "login_links_per_hour": 3,
    "session_days": 90,
    "mail_retry_hours": 24,
    "club_contact": "",
    "login_url": "https://club.example/login",
}

# name: (lowest, highest, whole numbers only)
NUMBERS = {
    "late_window_hours": (0, 24 * 30, False),
    "claim_hours": (0.01, 24 * 30, False),
    "reminder_days": (0, 60, True),
    "reminder_hour": (0, 23, True),
    # The sign-up call names a single guest, so more than one cannot be booked.
    "guests_per_member": (0, 1, True),
    "login_link_days": (1, 365, True),
    "login_links_per_hour": (1, 1000, True),
    "session_days": (1, 3650, True),
    "mail_retry_hours": (0, 24 * 30, False),
}


class ConfigError(Exception):
    pass


class Config:
    def __init__(self, values):
        for name, value in values.items():
            setattr(self, name, value)
        self.zone = ZoneInfo(values["timezone"])


def load(data_dir):
    path = os.path.join(data_dir, "config.json")
    if not os.path.exists(path):
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(DEFAULTS, handle, indent=2)
            handle.write("\n")
    try:
        with open(path, encoding="utf-8-sig") as handle:
            given = json.load(handle)
    except (OSError, ValueError) as error:
        raise ConfigError(f"{path} cannot be read as JSON: {error}") from error
    if not isinstance(given, dict):
        raise ConfigError(f"{path} must contain a JSON object, in {{ }}")

    unknown = sorted(set(given) - set(DEFAULTS))
    if unknown:
        raise ConfigError(f"{path}: unknown setting(s): {', '.join(unknown)}")
    values = {**DEFAULTS, **given}

    for name, (low, high, whole) in NUMBERS.items():
        value = values[name]
        kinds = int if whole else (int, float)
        if isinstance(value, bool) or not isinstance(value, kinds) or not low <= value <= high:
            noun = "a whole number" if whole else "a number"
            raise ConfigError(f"{path}: {name} must be {noun} from {low} to {high}")
    try:
        ZoneInfo(values["timezone"])
    except Exception as error:
        raise ConfigError(f"{path}: timezone {values['timezone']!r} is not a known time zone") from error
    if values["club_contact"] not in ("", None):
        values["club_contact"] = clean_email(values["club_contact"])
        if values["club_contact"] is None:
            raise ConfigError(f"{path}: club_contact is not an email address")
    if not isinstance(values["login_url"], str) or not values["login_url"].startswith("http"):
        raise ConfigError(f"{path}: login_url must be a web address")
    return Config(values)
