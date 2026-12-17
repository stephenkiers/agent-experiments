"""Settings from DATA_DIR/config.json. Read once, at start-up."""
import json
import logging
import os
from zoneinfo import ZoneInfo

# name: (default, lowest allowed, highest allowed) for the whole-number settings
NUMBERS = {
    "late_window_hours": (24, 0, 8760),
    "reminder_days": (2, 0, 365),
    "reminder_hour": (9, 0, 23),
    "guest_limit": (1, 0, 1),
    "login_link_days": (7, 1, 3650),
    "session_days": (90, 1, 3650),
    "login_links_per_hour": (3, 1, 1000),
    "mail_retry_hours": (24, 0, 8760),
}
DEFAULT_TIMEZONE = "Europe/London"


class ConfigError(Exception):
    pass


class Config:
    def __init__(self, values):
        unknown = set(values) - set(NUMBERS) - {"timezone", "club_contact"}
        for name in sorted(unknown):
            logging.warning("config.json: unknown setting %r ignored", name)
        for name, (default, low, high) in NUMBERS.items():
            value = values.get(name, default)
            if type(value) is not int or not low <= value <= high:
                raise ConfigError(f"config.json: {name} must be a whole number from {low} to {high}")
            setattr(self, name, value)

        timezone = values.get("timezone") or DEFAULT_TIMEZONE
        try:
            self.timezone = ZoneInfo(timezone)
        except Exception:
            raise ConfigError(f"config.json: timezone {timezone!r} is not a known time zone") from None

        contact = values.get("club_contact") or None
        if contact is not None and (not isinstance(contact, str) or "@" not in contact):
            raise ConfigError("config.json: club_contact must be an email address")
        self.club_contact = contact.strip() if contact else None


def load(data_dir):
    """Read config.json, writing one with the standard values if there is none."""
    path = os.path.join(data_dir, "config.json")
    if not os.path.exists(path):
        values = {name: spec[0] for name, spec in NUMBERS.items()}
        values.update(timezone=DEFAULT_TIMEZONE, club_contact=None)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(values, f, indent=2)
            f.write("\n")
    try:
        with open(path, encoding="utf-8-sig") as f:
            values = json.load(f)
    except (OSError, ValueError) as e:
        raise ConfigError(f"config.json cannot be read: {e}") from None
    if not isinstance(values, dict):
        raise ConfigError("config.json must be a JSON object")
    return Config(values)
