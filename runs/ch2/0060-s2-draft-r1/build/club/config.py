"""Settings from DATA_DIR/config.json, read once when the service starts."""

import json
import os
import sys
from zoneinfo import ZoneInfo

DEFAULTS = {
    "club_name": "Walking Club",
    "club_contact": None,
    "timezone": "Europe/London",
    "reminder_days": 2,
    "reminder_hour": 9,
    "late_window_hours": 24,
    "empty_place_alert_hours": 6,
    "guest_limit": 1,
    # Asked for by the client, but no rule has been agreed for it yet.
    # It is accepted so the file can hold it; nothing reads it.
    "claim_hours": None,
    "mail_sender": "club.outbox",
}


class ConfigError(Exception):
    pass


class Config:
    def __init__(self, values=None):
        merged = dict(DEFAULTS)
        for key, value in (values or {}).items():
            name = "mail_sender" if key == "MAIL_SENDER" else key
            if name not in DEFAULTS:
                print("config.json: ignoring unknown setting %r" % key, file=sys.stderr)
                continue
            merged[name] = value
        _check(merged)
        self.__dict__.update(merged)
        self.zone = ZoneInfo(merged["timezone"])


def _check(values):
    def whole(name, low, high):
        value = values[name]
        if type(value) is not int or not low <= value <= high:
            raise ConfigError("%s must be a whole number from %d to %d" % (name, low, high))

    def hours(name):
        value = values[name]
        if type(value) not in (int, float) or not 0 <= value <= 24 * 366:
            raise ConfigError("%s must be a number of hours, 0 or more" % name)

    whole("reminder_days", 0, 366)
    whole("reminder_hour", 0, 23)
    whole("guest_limit", 0, 20)
    hours("late_window_hours")
    hours("empty_place_alert_hours")
    for name in ("club_name", "timezone", "mail_sender"):
        if not isinstance(values[name], str) or not values[name].strip():
            raise ConfigError("%s must be some text" % name)
    contact = values["club_contact"]
    if contact not in (None, "") and not (isinstance(contact, str) and contact.count("@") == 1):
        raise ConfigError("club_contact must be an email address")
    try:
        ZoneInfo(values["timezone"])
    except Exception:
        raise ConfigError("unknown timezone %r" % values["timezone"])


def load(data_dir):
    path = os.path.join(data_dir, "config.json")
    try:
        with open(path, encoding="utf-8") as handle:
            values = json.load(handle)
    except FileNotFoundError:
        return Config()
    except ValueError as error:
        raise ConfigError("config.json is not valid JSON: %s" % error)
    if not isinstance(values, dict):
        raise ConfigError("config.json must be a JSON object")
    return Config(values)
