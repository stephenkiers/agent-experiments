"""Settings and the clock."""

import json
import os
from dataclasses import dataclass, fields
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

TIME_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
REPO_ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Config:
    timezone: str = "Europe/London"
    late_window_hours: int = 24
    reminder_days: int = 2
    reminder_hour: int = 9
    empty_place_alert_hours: int = 6

    @property
    def zone(self):
        return ZoneInfo(self.timezone)


def load_config(data_dir):
    """Read config.json from the repository, then let DATA_DIR/config.json override it."""
    values = {}
    for path in (REPO_ROOT / "config.json", Path(data_dir) / "config.json"):
        if path.exists():
            values.update(json.loads(path.read_text(encoding="utf-8")))

    unknown = set(values) - {f.name for f in fields(Config)}
    if unknown:
        raise ValueError(f"Unknown setting(s) in config.json: {', '.join(sorted(unknown))}")
    config = Config(**values)
    for f in fields(Config):
        value = getattr(config, f.name)
        if f.name != "timezone" and (type(value) is not int or value < 0):
            raise ValueError(f"Setting {f.name} must be a whole number, 0 or more")
    if config.reminder_hour > 23:
        raise ValueError("Setting reminder_hour must be between 0 and 23")
    config.zone  # fail at startup, not at the first email, if the name is wrong
    return config


def format_time(moment):
    return moment.astimezone(timezone.utc).strftime(TIME_FORMAT)


def parse_time(text):
    """Parse an ISO 8601 time into an aware UTC datetime. Raises ValueError."""
    text = text.strip()
    if "T" not in text:
        raise ValueError("a date and a time are both needed")
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    moment = datetime.fromisoformat(text)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc).replace(microsecond=0)


class Clock:
    """The current time, taken from DATA_DIR/now.txt when that file exists."""

    def __init__(self, data_dir):
        self._path = os.path.join(data_dir, "now.txt")
        self._last_read = None

    def now(self):
        try:
            with open(self._path, encoding="utf-8") as handle:
                self._last_read = parse_time(handle.read())
            return self._last_read
        except FileNotFoundError:
            self._last_read = None
        except ValueError:
            # The file may be caught half-written; keep the last good value.
            if self._last_read:
                return self._last_read
        return datetime.now(timezone.utc).replace(microsecond=0)
