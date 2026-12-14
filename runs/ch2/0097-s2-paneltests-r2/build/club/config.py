"""DATA_DIR/config.json: the numbers and settings the committee can change.

Read once at start. A missing setting takes its usual value; an unknown or invalid one stops the
server, with the reason.
"""
import json
import os
from zoneinfo import ZoneInfo

DEFAULTS = {
    "timezone": "Europe/London",
    "late_window_hours": 24,     # before a trip, when free places go to whoever accepts first
    "claim_hours": 24,           # how long a lone free place is offered to someone with a guest
    "reminder_days": 2,
    "reminder_hour": 9,
    "max_guests": 1,             # 0 or 1
    "login_links_per_hour": 3,
    "login_link_days": 7,
    "session_days": 90,
    "mail_retry_hours": 24,
    "club_contact": None,        # if unset, the longest-standing organiser
    "mail_sender": "outbox",     # the MAIL_SENDER environment variable overrides this
}

# name: (lowest, highest) for the whole-number settings
WHOLE_NUMBERS = {
    "late_window_hours": (0, 24 * 30),
    "claim_hours": (1, 24 * 30),
    "reminder_days": (0, 60),
    "reminder_hour": (0, 23),
    "max_guests": (0, 1),
    "login_links_per_hour": (1, 1000),
    "login_link_days": (1, 365),
    "session_days": (1, 3650),
    "mail_retry_hours": (0, 24 * 30),
}


class ConfigError(Exception):
    pass


def load(data_dir):
    path = os.path.join(data_dir, "config.json")
    if not os.path.exists(path):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(DEFAULTS, f, indent=2)
            f.write("\n")
    try:
        with open(path, encoding="utf-8") as f:
            given = json.load(f)
    except (OSError, ValueError) as error:
        raise ConfigError(f"{path} cannot be read as JSON: {error}")
    if not isinstance(given, dict):
        raise ConfigError(f"{path} must hold a JSON object")
    unknown = sorted(set(given) - set(DEFAULTS))
    if unknown:
        raise ConfigError(f"{path}: unknown setting {', '.join(unknown)}")
    config = {**DEFAULTS, **given}
    for name, (low, high) in WHOLE_NUMBERS.items():
        value = config[name]
        if type(value) is not int or not low <= value <= high:
            raise ConfigError(f"{path}: {name} must be a whole number from {low} to {high}")
    try:
        config["zone"] = ZoneInfo(config["timezone"])
    except Exception:
        raise ConfigError(f"{path}: timezone {config['timezone']!r} is not a known time zone")
    contact = config["club_contact"]
    if contact not in (None, "") and not (isinstance(contact, str) and "@" in contact
                                          and not any(c.isspace() for c in contact)):
        raise ConfigError(f"{path}: club_contact must be an email address or null")
    if not isinstance(config["mail_sender"], str):
        raise ConfigError(f"{path}: mail_sender must be text")
    return config
