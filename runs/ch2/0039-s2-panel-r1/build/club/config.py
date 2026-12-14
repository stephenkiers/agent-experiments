"""The club's settings, in DATA_DIR/config.json.

The file is read every time it is needed, so changes apply without a restart.
A missing or unusable value falls back to the default below.
"""
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

DEFAULTS = {
    "timezone": "Europe/London",
    "late_window_hours": 24,
    "reminder_days": 2,
    "reminder_hour": 9,
    "guests_per_member": 1,
    "login_link_days": 7,
    "session_days": 90,
    "login_links_per_hour": 3,
    "mail_retry_hours": 72,
    "club_contact": "",
    "login_url": "https://club.example/login",
}

# Allowed range for each number.
LIMITS = {
    "late_window_hours": (0, 24 * 30),
    "reminder_days": (0, 60),
    "reminder_hour": (0, 23),
    "guests_per_member": (0, 10),
    "login_link_days": (1, 365),
    "session_days": (1, 730),
    "login_links_per_hour": (1, 100),
    "mail_retry_hours": (1, 24 * 30),
}


class Settings(dict):
    """One reading of the configuration, with the time helpers that depend on it."""

    @property
    def zone(self):
        return ZoneInfo(self["timezone"])

    def local(self, moment):
        return moment.astimezone(self.zone)

    def describe(self, moment):
        """A time as written in emails, e.g. Saturday 1 May 2027 at 09:00."""
        local = self.local(moment)
        return f"{local:%A} {local.day} {local:%B %Y} at {local:%H:%M}"

    def short(self, moment):
        return f"{self.local(moment):%Y-%m-%d %H:%M}"

    def reminder_due(self, starts_at):
        day = self.local(starts_at).date() - timedelta(days=self["reminder_days"])
        due = datetime(day.year, day.month, day.day, self["reminder_hour"], tzinfo=self.zone)
        return due.astimezone(timezone.utc)

    def is_late(self, starts_at, now):
        """Inside the window where freed places are offered rather than given out."""
        return now >= starts_at - timedelta(hours=self["late_window_hours"])


class Config:
    def __init__(self, data_dir):
        self.path = os.path.join(data_dir, "config.json")
        self._warned = set()

    def create_if_missing(self):
        try:
            with open(self.path, "x", encoding="utf-8") as handle:
                json.dump(DEFAULTS, handle, indent=2)
                handle.write("\n")
        except FileExistsError:
            pass

    def _warn(self, message):
        if message not in self._warned:
            self._warned.add(message)
            print(f"warning: {self.path}: {message}", file=sys.stderr)

    def load(self):
        settings = Settings(DEFAULTS)
        try:
            with open(self.path, encoding="utf-8") as handle:
                given = json.load(handle)
            if not isinstance(given, dict):
                raise ValueError("not a JSON object")
        except FileNotFoundError:
            return settings
        except (OSError, ValueError) as error:
            self._warn(f"cannot be read, using defaults ({error})")
            return settings
        for key, value in given.items():
            if key not in DEFAULTS:
                self._warn(f"unknown setting {key!r} ignored")
            elif self._usable(key, value):
                settings[key] = value
            else:
                self._warn(f"bad value for {key!r}, using {DEFAULTS[key]!r}")
        return settings

    @staticmethod
    def _usable(key, value):
        if key in LIMITS:
            low, high = LIMITS[key]
            return type(value) is int and low <= value <= high
        if not isinstance(value, str):
            return False
        if key == "timezone":
            try:
                ZoneInfo(value)
            except Exception:  # ZoneInfo raises several unrelated types
                return False
        return True
