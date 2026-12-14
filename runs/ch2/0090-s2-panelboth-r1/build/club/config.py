"""Settings from DATA_DIR/config.json. Read once at start-up."""
import json
import logging
import os
from types import SimpleNamespace
from zoneinfo import ZoneInfo

from .validate import clean_email

# name: (default, smallest, largest)
NUMBERS = {
    "late_window_hours": (24, 0, 24 * 365),
    "reminder_days": (2, 0, 365),
    "reminder_hour": (9, 0, 23),
    "guest_limit": (1, 0, 1),
    "login_link_days": (7, 1, 365),
    "session_days": (90, 1, 3650),
    "login_links_per_hour": (3, 1, 1000),
    "mail_retry_hours": (24, 0, 24 * 365),
}
DEFAULT_TIMEZONE = "Europe/London"


class ConfigError(Exception):
    pass


def load(data_dir):
    path = os.path.join(data_dir, "config.json")
    if not os.path.exists(path):
        _write_defaults(path)
    try:
        with open(path, encoding="utf-8-sig") as handle:
            raw = json.load(handle)
    except (OSError, ValueError) as error:
        raise ConfigError("config.json cannot be read: %s" % error)
    if not isinstance(raw, dict):
        raise ConfigError("config.json must hold one JSON object")

    settings = SimpleNamespace()
    for name, (default, low, high) in NUMBERS.items():
        value = raw.get(name, default)
        if type(value) is not int or not low <= value <= high:
            raise ConfigError("setting %s must be a whole number from %d to %d" % (name, low, high))
        setattr(settings, name, value)

    zone = raw.get("timezone") or DEFAULT_TIMEZONE
    try:
        settings.timezone = ZoneInfo(zone)
    except Exception:
        raise ConfigError("setting timezone is not a known time zone: %r" % zone)

    contact = raw.get("club_contact")
    settings.club_contact = clean_email(contact) if contact else None
    if contact and not settings.club_contact:
        raise ConfigError("setting club_contact must be one email address")

    for name in set(raw) - set(NUMBERS) - {"timezone", "club_contact"}:
        logging.warning("config.json: ignoring unknown setting %r", name)
    return settings


def _write_defaults(path):
    """So the committee has a file with every setting in it to edit."""
    values = {name: spec[0] for name, spec in NUMBERS.items()}
    values["timezone"] = DEFAULT_TIMEZONE
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(values, handle, indent=2)
        handle.write("\n")
