"""The club's own values, read once from DATA_DIR/config.json."""

import json
from dataclasses import dataclass, fields
from zoneinfo import ZoneInfo

from .errors import StartupError


@dataclass(frozen=True)
class Config:
    club_name: str = "Walking Club"
    timezone: str = "Europe/London"
    reminder_days: int = 2
    reminder_hour: int = 9
    late_window_hours: int = 24
    guest_limit: int = 1
    empty_place_alert_hours: int = 6
    claim_hours: int = 24
    club_contact: str = ""

    @property
    def zone(self):
        return ZoneInfo(self.timezone)


# Allowed range for each whole-number setting.
_RANGES = {
    "reminder_days": (0, 365),
    "reminder_hour": (0, 23),
    "late_window_hours": (0, 8760),
    "guest_limit": (0, 20),
    "empty_place_alert_hours": (0, 8760),
    "claim_hours": (1, 8760),
}


def load(path):
    """Read the settings. A missing file means the defaults; a bad one stops the server."""
    try:
        with open(path, encoding="utf-8") as handle:
            raw = json.load(handle)
    except FileNotFoundError:
        return Config()
    except (OSError, ValueError) as error:
        raise StartupError(f"Cannot read {path}: {error}") from error
    if not isinstance(raw, dict):
        raise StartupError(f"{path} must hold a JSON object.")

    known = {field.name for field in fields(Config)}
    for key, value in raw.items():
        if key not in known:
            raise StartupError(f"{path} has an unknown setting: {key!r}.")
        if key in _RANGES:
            low, high = _RANGES[key]
            if type(value) is not int or not low <= value <= high:
                raise StartupError(f"{path}: {key} must be a whole number from {low} to {high}.")
        elif not isinstance(value, str) or not value.strip():
            raise StartupError(f"{path}: {key} must be a non-empty piece of text.")

    config = Config(**raw)
    try:
        config.zone
    except Exception as error:  # ZoneInfo raises several unrelated types
        raise StartupError(f"{path}: unknown time zone {config.timezone!r}.") from error
    if config.club_contact and "@" not in config.club_contact:
        raise StartupError(f"{path}: club_contact must be an email address.")
    return config
