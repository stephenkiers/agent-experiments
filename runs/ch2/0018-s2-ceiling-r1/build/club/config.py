"""The club's own values, read once at start from DATA_DIR/config.json."""

import json
import os
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from .errors import StartupError


@dataclass(frozen=True)
class Config:
    club_name: str = "Walking Club"
    timezone: str = "Europe/London"
    reminder_days: int = 2
    reminder_hour: int = 9
    late_window_hours: float = 24
    guest_limit: int = 1
    empty_place_alert_hours: float = 6
    claim_hours: float = 24
    club_contact: str = ""

    @property
    def zone(self):
        return ZoneInfo(self.timezone)

    def local(self, moment):
        return moment.astimezone(self.zone)

    def show(self, moment):
        """A time as the API reports it: ISO 8601 in the club's zone."""
        return self.local(moment).isoformat()

    def words(self, moment):
        """A time as it is written in mail: Saturday 1 May 2027 at 09:00."""
        local = self.local(moment)
        return f"{local:%A} {local.day} {local:%B %Y} at {local:%H:%M}"

    def late_from(self, starts_at):
        return starts_at - timedelta(hours=self.late_window_hours)

    def alert_at(self, starts_at):
        return starts_at - timedelta(hours=self.empty_place_alert_hours)

    def reminder_at(self, starts_at):
        day = self.local(starts_at).date() - timedelta(days=self.reminder_days)
        return datetime.combine(day, time(self.reminder_hour), tzinfo=self.zone)


def _whole(low, high):
    return (lambda v: type(v) is int and low <= v <= high,
            f"a whole number from {low} to {high}")


def _hours(allow_zero):
    def check(value):
        if type(value) not in (int, float) or not value <= 8760:
            return False
        return value >= 0 if allow_zero else value > 0
    return check, "a number of hours" + ("" if allow_zero else " above zero")


_TEXT = (lambda v: isinstance(v, str) and v.strip() and v.isprintable(), "a line of text")

_RULES = {
    "club_name": _TEXT,
    "timezone": _TEXT,
    "reminder_days": _whole(0, 365),
    "reminder_hour": _whole(0, 23),
    "late_window_hours": _hours(allow_zero=True),
    "guest_limit": _whole(0, 1),  # a booking is one member and at most one guest
    "empty_place_alert_hours": _hours(allow_zero=True),
    "claim_hours": _hours(allow_zero=False),
    "club_contact": (lambda v: isinstance(v, str) and "@" in v and v.isprintable(),
                     "an email address"),
}


def load(data_dir):
    """Read the config. Anything wrong stops the server rather than being guessed at."""
    path = os.path.join(data_dir, "config.json")
    try:
        with open(path, encoding="utf-8-sig") as handle:
            values = json.load(handle)
    except FileNotFoundError:
        return Config()
    except (OSError, ValueError) as error:
        raise StartupError(f"Cannot read {path}: {error}")

    if not isinstance(values, dict):
        raise StartupError(f"{path} must contain a JSON object.")
    for key, value in values.items():
        if key not in _RULES:
            raise StartupError(f"{path} has an unknown setting '{key}'.")
        check, expected = _RULES[key]
        if not check(value):
            raise StartupError(f"{path}: '{key}' must be {expected}.")
    config = Config(**values)
    try:
        config.zone
    except Exception:
        raise StartupError(f"{path}: unknown time zone '{config.timezone}'.")
    return config
