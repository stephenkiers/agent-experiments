"""The club's settings, read from DATA_DIR/config.json when the server starts.

Every key is optional. A file with a wrong value, or a key this server does not
know, stops the server with a plain message: nothing falls back silently.
"""

import json
import os
from dataclasses import dataclass, fields, replace
from typing import Optional
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


class ConfigError(Exception):
    """A start-up problem. The text is one plain line, shown to whoever runs the server."""


@dataclass(frozen=True)
class Config:
    club_name: str = "The club"
    timezone: str = "Europe/London"
    reminder_days: int = 2          # reminder goes out this many days before the trip
    reminder_hour: int = 9          # ... at this hour, club time
    late_window_hours: float = 24   # inside this many hours of the start, places are offered, not moved up
    guest_limit: int = 1            # 0 forbids guests; 1 allows one guest per member per trip
    empty_place_alert_hours: float = 6  # organisers are mailed if a place is still empty this long before the start
    claim_hours: float = 24         # how long a place offered to a waiting pair stays open
    club_contact: Optional[str] = None  # used for replies when a trip has no contacts left
    site_url: str = "https://club.example"

    @property
    def zone(self):
        """The club's time zone, as a ZoneInfo."""
        return ZoneInfo(self.timezone)


def load_config(path):
    """Read and check the config file at `path`. A missing file means all defaults."""
    if not os.path.exists(path):
        return Config()
    try:
        with open(path, encoding="utf-8") as handle:
            raw = json.load(handle)
    except json.JSONDecodeError as error:
        raise ConfigError(f"The config file {path} is not valid JSON (line {error.lineno}).")
    except OSError as error:
        raise ConfigError(f"The config file {path} could not be read: {error.strerror}.")
    if not isinstance(raw, dict):
        raise ConfigError(f"The config file {path} must hold one JSON object.")

    known = {field.name for field in fields(Config)}
    unknown = sorted(set(raw) - known)
    if unknown:
        raise ConfigError(f"The config file has unknown settings ({', '.join(unknown)}). Check the spelling.")

    values = {name: _check(name, value) for name, value in raw.items()}
    return replace(Config(), **values)


def _check(name, value):
    """Check one setting and return it in the form the Config expects."""
    if name in ("club_name", "site_url"):
        if not isinstance(value, str) or not value.strip():
            raise ConfigError(f"The setting {name} must be some text.")
        return value.strip()
    if name == "timezone":
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError, TypeError):
            raise ConfigError(f"The time zone {value!r} is not known. Use a name such as Europe/London.")
        return value
    if name == "club_contact":
        if value is None:
            return None
        if not isinstance(value, str) or "@" not in value:
            raise ConfigError("The setting club_contact must be an email address, or null.")
        return value.strip()
    if name == "reminder_days":
        return _whole(name, value, 0, 60)
    if name == "reminder_hour":
        return _whole(name, value, 0, 23)
    if name == "guest_limit":
        return _whole(name, value, 0, 1)
    if name in ("late_window_hours", "empty_place_alert_hours"):
        return _amount(name, value, positive=False)
    if name == "claim_hours":
        return _amount(name, value, positive=True)
    raise ConfigError(f"The setting {name} is not known.")  # unreachable: keys are checked first


def _whole(name, value, low, high):
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise ConfigError(f"The setting {name} must be a whole number from {low} to {high}.")
    return value


def _amount(name, value, positive):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ConfigError(f"The setting {name} must be a number.")
    if value < 0 or (positive and value == 0):
        raise ConfigError(f"The setting {name} must be {'above zero' if positive else 'zero or more'}.")
    return value
