"""Club settings, read from DATA_DIR/config.json when the server starts."""

import json
import os
from zoneinfo import ZoneInfo

from . import validate

# name: (default, lowest allowed, highest allowed)
NUMBERS = {
    "late_window_hours": (24, 0, 24 * 365),
    "reminder_days": (2, 0, 365),
    "reminder_hour": (9, 0, 23),
    "login_link_days": (7, 1, 3650),
    "login_links_per_hour": (3, 1, 1000),
    "session_days": (90, 1, 3650),
    "guest_limit": (1, 0, 1),
    "mail_retry_minutes": (15, 1, 100_000),
    "mail_retry_hours": (24, 0, 100_000),
}
DEFAULT_TIMEZONE = "Europe/London"


class ConfigError(Exception):
    pass


class Config:
    def __init__(self, values, default_contact):
        if not isinstance(values, dict):
            raise ConfigError("config.json must hold a JSON object.")
        self.unknown = sorted(set(values) - set(NUMBERS) - {"timezone", "club_contact"})
        for name, (default, low, high) in NUMBERS.items():
            value = values.get(name, default)
            if type(value) is not int or not low <= value <= high:
                raise ConfigError(f"Setting '{name}' must be a whole number from {low} to {high}.")
            setattr(self, name, value)

        self.timezone = values.get("timezone", DEFAULT_TIMEZONE)
        try:
            self.zone = ZoneInfo(self.timezone)
        except Exception:
            raise ConfigError("Setting 'timezone' must be a time zone name "
                              "such as Europe/London.") from None

        contact = values.get("club_contact", default_contact)
        if contact and not (isinstance(contact, str) and validate.is_email(contact.strip())):
            raise ConfigError("Setting 'club_contact' must be one email address.")
        self.club_contact = contact.strip() if contact else ""

    def as_dict(self):
        values = {name: getattr(self, name) for name in NUMBERS}
        values["timezone"] = self.timezone
        if self.club_contact:
            values["club_contact"] = self.club_contact
        return values


def path(data_dir):
    return os.path.join(data_dir, "config.json")


def load(data_dir, default_contact):
    try:
        with open(path(data_dir), encoding="utf-8-sig") as handle:
            values = json.load(handle)
    except FileNotFoundError:
        values = {}
    except (OSError, ValueError) as error:
        raise ConfigError(f"config.json can't be read: {error}") from None
    return Config(values, default_contact)
