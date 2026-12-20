"""The committee's settings, kept in DATA_DIR/config.json and re-read when used."""
import json
import math
from dataclasses import asdict, dataclass
from pathlib import Path
from zoneinfo import ZoneInfo

from .common import log


class ConfigError(Exception):
    pass


@dataclass(frozen=True)
class Config:
    late_window_hours: int = 24
    claim_hours: int = 24
    reminder_days: int = 2
    reminder_hour: int = 9
    timezone: str = "Europe/London"
    club_contact: str = ""
    signup_closes_hours: float = 0

    @property
    def zone(self):
        return ZoneInfo(self.timezone)


# name -> (smallest, largest) allowed
NUMBERS = {
    "late_window_hours": (0, 8760),
    "claim_hours": (1, 8760),
    "reminder_days": (0, 365),
    "reminder_hour": (0, 23),
}


def parse(text):
    try:
        data = json.loads(text)
    except ValueError as error:
        raise ConfigError(f"config.json is not valid JSON: {error}")
    if not isinstance(data, dict):
        raise ConfigError("config.json must hold one JSON object")
    unknown = sorted(set(data) - set(asdict(Config())))
    if unknown:
        raise ConfigError(f"config.json has unknown settings: {', '.join(unknown)}")
    for name, (low, high) in NUMBERS.items():
        value = data.get(name, low)
        if type(value) is not int or not low <= value <= high:
            raise ConfigError(f"config.json: {name} must be a whole number from {low} to {high}")
    closes = data.get("signup_closes_hours", 0)
    # JSON as Python reads it also allows NaN and Infinity, which aren't numbers of hours.
    if type(closes) not in (int, float) or not closes >= 0 or closes == math.inf:
        raise ConfigError("config.json: signup_closes_hours must be a number, 0 or more")
    config = Config(**data)
    if not isinstance(config.club_contact, str) or (
            config.club_contact and "@" not in config.club_contact):
        raise ConfigError('config.json: club_contact must be an email address or ""')
    try:
        config.zone
    except Exception:
        raise ConfigError(f"config.json: timezone {config.timezone!r} is not a known zone name")
    return config


class ConfigFile:
    def __init__(self, data_dir):
        self.path = Path(data_dir) / "config.json"
        self._last = Config()
        self._reported = None

    def write_defaults_if_missing(self):
        if not self.path.exists():
            self.path.write_text(json.dumps(asdict(Config()), indent=2) + "\n")

    def load_strict(self):
        """Used at start-up: a mistake stops the service."""
        if self.path.exists():
            try:
                self._last = parse(self.path.read_text(encoding="utf-8-sig"))
            except (OSError, UnicodeError) as error:
                raise ConfigError(f"config.json could not be read: {error}")
        else:
            self._last = Config()
        return self._last

    def load(self):
        """Used while running: after a bad edit, carry on with the last good settings."""
        try:
            self.load_strict()
            self._reported = None
        except ConfigError as error:
            if str(error) != self._reported:
                self._reported = str(error)
                log.error("%s (still using the previous settings)", error)
        return self._last
