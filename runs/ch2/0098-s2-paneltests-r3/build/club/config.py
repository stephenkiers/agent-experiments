"""DATA_DIR/config.json: the numbers and settings the committee may change."""
import json
import os
from zoneinfo import ZoneInfo

from . import validate

DEFAULTS = {
    "claim_hours": 24,
    "late_window_hours": 24,
    "reminder_days": 2,
    "reminder_hour": 9,
    "timezone": "Europe/London",
    "club_contact": "",
    "login_link_days": 7,
    "login_links_per_hour": 3,
    "session_days": 90,
    "mail_retry_hours": 24,
    "mail_sender": "outbox",
}

# name: (lowest, highest, whole numbers only)
_NUMBERS = {
    "claim_hours": (0.01, 24 * 365, False),
    "late_window_hours": (0, 24 * 365, False),
    "reminder_days": (0, 365, True),
    "reminder_hour": (0, 23, True),
    "login_link_days": (1, 365, True),
    "login_links_per_hour": (1, 1000, True),
    "session_days": (1, 3650, True),
    "mail_retry_hours": (0, 24 * 30, False),
}


class ConfigError(Exception):
    pass


def load(data_dir, environ, senders):
    """Reads the settings, creating the file on first start. Refuses nonsense."""
    path = os.path.join(data_dir, "config.json")
    if not os.path.exists(path):
        with open(path, "w") as handle:
            json.dump(DEFAULTS, handle, indent=2)
    try:
        with open(path) as handle:
            written = json.load(handle)
    except (OSError, ValueError) as error:
        raise ConfigError("config.json cannot be read: %s" % error)
    if not isinstance(written, dict):
        raise ConfigError("config.json must hold a JSON object")
    config = dict(DEFAULTS, **written)
    if environ.get("MAIL_SENDER"):
        config["mail_sender"] = environ["MAIL_SENDER"]
    _check(config, senders)
    return config


def _check(config, senders):
    for name, (low, high, whole) in _NUMBERS.items():
        value = config[name]
        kinds = int if whole else (int, float)
        if isinstance(value, bool) or not isinstance(value, kinds) or not low <= value <= high:
            raise ConfigError("%s must be a %snumber from %s to %s, not %r" % (
                name, "whole " if whole else "", low, high, value))
    try:
        ZoneInfo(config["timezone"])
    except Exception:
        raise ConfigError("timezone is not a known time zone: %r" % config["timezone"])
    contact = config["club_contact"]
    if contact != "" and not validate.looks_like_email(contact):
        raise ConfigError("club_contact is not an email address: %r" % contact)
    if not isinstance(config["mail_sender"], str) or config["mail_sender"] not in senders:
        raise ConfigError("MAIL_SENDER (mail_sender) must be one of %s, not %r" % (
            ", ".join(sorted(senders)), config["mail_sender"]))
