"""Settings from DATA_DIR/config.json. Read once, at startup."""
import json
import os
from dataclasses import dataclass, fields
from zoneinfo import ZoneInfo


class ConfigError(ValueError):
    pass


@dataclass(frozen=True)
class Config:
    club_name: str = "Walking Club"
    timezone: str = "Europe/London"
    club_contact: str = ""
    late_window_hours: float = 24
    claim_hours: float = 24
    reminder_days: int = 2
    reminder_hour: int = 9
    empty_place_alert_hours: float = 6
    guest_limit: int = 1

    @property
    def zone(self):
        return ZoneInfo(self.timezone)


def load(data_dir):
    path = os.path.join(data_dir, "config.json")
    try:
        with open(path, encoding="utf-8") as handle:
            raw = json.load(handle)
    except FileNotFoundError:
        return Config()
    except (OSError, ValueError) as error:
        raise ConfigError(f"{path} cannot be read: {error}")
    if not isinstance(raw, dict):
        raise ConfigError(f"{path} must hold a JSON object.")

    known = {field.name: field.type for field in fields(Config)}
    unknown = sorted(set(raw) - set(known))
    if unknown:
        # A misspelt setting would otherwise be ignored without anyone noticing.
        raise ConfigError(f"{path} has unknown settings: {', '.join(unknown)}")
    for name, value in raw.items():
        wanted = {str: (str,), int: (int,), float: (int, float)}[known[name]]
        if isinstance(value, bool) or not isinstance(value, wanted):
            raise ConfigError(f"{path}: {name} has the wrong type.")
        if known[name] is not str and not 0 <= value <= 8760:
            raise ConfigError(f"{path}: {name} must be between 0 and 8760.")

    config = Config(**raw)
    if config.reminder_hour > 23:
        raise ConfigError(f"{path}: reminder_hour must be from 0 to 23.")
    try:
        config.zone
    except Exception:
        raise ConfigError(f"{path}: unknown timezone {config.timezone!r}.")
    return config
