"""Club settings, read once at start from DATA_DIR/config.json."""

import json
import logging
from dataclasses import dataclass, fields
from zoneinfo import ZoneInfo


@dataclass(frozen=True)
class Config:
    late_window_hours: float = 24  # no automatic move-ups this close to a trip
    reminder_days: int = 2         # reminder goes out this many days before...
    reminder_hour: int = 9         # ...at this hour, club time
    timezone: str = "Europe/London"

    @property
    def zone(self):
        return ZoneInfo(self.timezone)


def load(path):
    """Return the settings in `path`; every key, and the file itself, is optional.

    A bad value stops the server, so that a typo is noticed straight away.
    """
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return Config()
    try:
        data = json.loads(text)
    except ValueError as error:
        raise SystemExit(f"{path} is not valid JSON: {error}")
    if not isinstance(data, dict):
        raise SystemExit(f"{path} must hold a JSON object")

    known = {field.name for field in fields(Config)}
    for key in sorted(set(data) - known):
        logging.warning("%s: ignoring unknown setting %r", path, key)
    config = Config(**{key: value for key, value in data.items() if key in known})
    _check(path, config)
    return config


def _check(path, config):
    def number(value, types, highest):
        return (isinstance(value, types) and not isinstance(value, bool)
                and 0 <= value <= highest)

    problems = []
    if not number(config.late_window_hours, (int, float), 24 * 365):
        problems.append("late_window_hours must be a number of hours, 0 or more")
    if not number(config.reminder_days, int, 365):
        problems.append("reminder_days must be a whole number of days, 0 or more")
    if not number(config.reminder_hour, int, 23):
        problems.append("reminder_hour must be a whole number from 0 to 23")
    try:
        config.zone
    except Exception:  # ZoneInfo raises several different types
        problems.append("timezone must be an IANA name such as Europe/London")
    if problems:
        raise SystemExit(f"{path}: " + "; ".join(problems))
