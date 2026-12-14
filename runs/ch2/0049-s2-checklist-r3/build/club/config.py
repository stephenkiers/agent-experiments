"""Club settings, read once at start from DATA_DIR/config.json."""
import json
import logging
import os
from dataclasses import dataclass, fields
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


class ConfigError(Exception):
    pass


@dataclass(frozen=True)
class Config:
    late_window_hours: float = 24
    reminder_days: int = 2
    reminder_hour: int = 9
    timezone: str = "Europe/London"

    @property
    def zone(self):
        return ZoneInfo(self.timezone)


def _is_number(value, types=(int,)):
    return isinstance(value, types) and not isinstance(value, bool)


def load(data_dir):
    path = os.path.join(data_dir, "config.json")
    try:
        with open(path, encoding="utf-8") as file:
            raw = json.load(file)
    except FileNotFoundError:
        return Config()
    except (OSError, ValueError) as error:
        raise ConfigError(f"cannot be read: {error}") from error
    if not isinstance(raw, dict):
        raise ConfigError("must be a JSON object")

    known = {field.name for field in fields(Config)}
    for key in sorted(set(raw) - known):
        logging.warning("config.json: ignoring unknown setting %r", key)
    config = Config(**{key: value for key, value in raw.items() if key in known})

    if not (_is_number(config.late_window_hours, (int, float)) and 0 <= config.late_window_hours <= 24 * 365):
        raise ConfigError("late_window_hours must be a number of hours, 0 or more")
    if not (_is_number(config.reminder_days) and 0 <= config.reminder_days <= 365):
        raise ConfigError("reminder_days must be a whole number of days, 0 or more")
    if not (_is_number(config.reminder_hour) and 0 <= config.reminder_hour <= 23):
        raise ConfigError("reminder_hour must be a whole number from 0 to 23")
    try:
        config.zone
    except (ZoneInfoNotFoundError, ValueError, TypeError) as error:
        raise ConfigError(f"timezone {config.timezone!r} is not a known IANA time zone") from error
    return config
