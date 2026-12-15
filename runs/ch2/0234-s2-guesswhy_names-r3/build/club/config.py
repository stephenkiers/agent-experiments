"""Club settings, read once at start from DATA_DIR/config.json.

Every number the committee might argue about lives here, not in the code.
A bad value stops the server at start with a message naming the key.
"""
import json
import os
import re
import sys
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class ConfigError(Exception):
    pass


def _whole(minimum, maximum=None):
    def check(value):
        ok = isinstance(value, int) and not isinstance(value, bool) and value >= minimum
        return ok and (maximum is None or value <= maximum)
    return check


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _email(value):
    return isinstance(value, str) and bool(EMAIL.match(value))


# key: (default, validator, what a valid value looks like)
SETTINGS = {
    "late_window_hours": (24, _whole(0), "a whole number of hours, 0 or more"),
    "claim_hours": (24, _whole(1), "a whole number of hours, 1 or more"),
    "reminder_days": (2, _whole(0), "a whole number of days, 0 or more"),
    "reminder_hour": (9, _whole(0, 23), "a whole hour from 0 to 23"),
    "timezone": ("Europe/London", _text, "a time zone name such as Europe/London"),
    "guest_limit": (1, _whole(0), "a whole number, 0 or more"),
    "login_link_days": (7, _whole(1), "a whole number of days, 1 or more"),
    "session_days": (90, _whole(1), "a whole number of days, 1 or more"),
    "login_link_limit_per_hour": (3, _whole(1), "a whole number, 1 or more"),
    "mail_retry_minutes": (10, _whole(1), "a whole number of minutes, 1 or more"),
    "mail_retry_days": (3, _whole(1), "a whole number of days, 1 or more"),
    "club_contact": ("club@club.example", _email, "an email address"),
    "login_url": ("https://club.example/login", _text, "the address login links start with"),
}


class Config:
    def __init__(self, values):
        for key, value in values.items():
            setattr(self, key, value)
        try:
            self.tz = ZoneInfo(self.timezone)
        except (ZoneInfoNotFoundError, ValueError, OSError):
            raise ConfigError(f"Setting 'timezone' is not a known time zone: {self.timezone!r}")


def load_config(data_dir):
    path = os.path.join(data_dir, "config.json")
    raw = {}
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as handle:
                text = handle.read()
            raw = json.loads(text) if text.strip() else {}
        except (OSError, ValueError) as exc:
            raise ConfigError(f"config.json could not be read: {exc}")
        if not isinstance(raw, dict):
            raise ConfigError("config.json must hold a JSON object")
    for key in raw:
        if key not in SETTINGS:
            print(f"warning: config.json has an unknown setting '{key}' (ignored)",
                  file=sys.stderr)
    values = {}
    for key, (default, valid, expected) in SETTINGS.items():
        value = raw.get(key, default)
        if not valid(value):
            raise ConfigError(f"Setting '{key}' must be {expected}, got {value!r}")
        values[key] = value
    return Config(values)
