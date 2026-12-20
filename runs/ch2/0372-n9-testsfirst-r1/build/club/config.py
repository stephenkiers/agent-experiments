"""Club settings from DATA_DIR/config.json, re-read whenever they are needed."""
import json
import math
import os
import zoneinfo
from dataclasses import dataclass

from . import errors


@dataclass(frozen=True)
class Config:
    late_window_hours: int = 24
    claim_hours: int = 24
    signup_closes_hours: float = 0   # 0: open until the start
    reminder_days: int = 2
    reminder_hour: int = 9
    timezone: str = "Europe/London"
    club_contact: str = ""

    @property
    def zone(self):
        return zoneinfo.ZoneInfo(self.timezone)


WHOLE_NUMBERS = {   # name: (smallest, largest)
    "late_window_hours": (0, 8760),
    "claim_hours": (1, 8760),
    "reminder_days": (0, 365),
    "reminder_hour": (0, 23),
}


class ConfigError(Exception):
    pass


def read(data_dir):
    """The settings as written. Raises ConfigError saying what is wrong."""
    try:
        with open(os.path.join(data_dir, "config.json"), encoding="utf-8-sig") as f:
            values = json.load(f)
    except FileNotFoundError:
        return Config()
    except (OSError, ValueError) as e:
        raise ConfigError(f"config.json cannot be read: {e}")
    if not isinstance(values, dict):
        raise ConfigError("config.json must be a JSON object, in { }.")
    for name, value in values.items():
        if name in WHOLE_NUMBERS:
            low, high = WHOLE_NUMBERS[name]
            if type(value) is not int or not low <= value <= high:
                raise ConfigError(f"config.json: {name} must be a whole number from {low} to {high}.")
        elif name == "signup_closes_hours":
            # NaN fails both comparisons; true and false are not numbers here.
            if type(value) not in (int, float) or not 0 <= value < math.inf:
                raise ConfigError(f"config.json: {name} must be a number of hours, 0 or more.")
        elif name == "timezone":
            try:
                zoneinfo.ZoneInfo(value)
            except Exception:
                raise ConfigError(f"config.json: timezone {value!r} is not a known time zone.")
        elif name == "club_contact":
            if not isinstance(value, str) or (value and "@" not in value):
                raise ConfigError('config.json: club_contact must be an email address or "".')
        else:
            raise ConfigError(f"config.json: there is no setting called {name!r}.")
    return Config(**values)


class Settings:
    """Current settings; a mistake made while running keeps the last good ones."""

    def __init__(self, data_dir):
        self.data_dir = data_dir
        self.last_good = read(data_dir)   # a mistake at start-up stops the start
        self.reported = None

    def current(self):
        try:
            self.last_good = read(self.data_dir)
            self.reported = None
        except ConfigError as e:
            if str(e) != self.reported:
                self.reported = str(e)
                errors.record(self.data_dir, f"{e} Still using the previous settings.")
        return self.last_good
