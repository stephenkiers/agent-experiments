"""Club settings.

Defaults live here. They can be overridden by `config.json` next to
server.py and then by `DATA_DIR/config.json` (later files win).
"""

import json
import os
import sys
from dataclasses import dataclass, fields
from datetime import timezone

try:
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
except ImportError:  # pragma: no cover - Python < 3.9
    ZoneInfo = None
    ZoneInfoNotFoundError = Exception


@dataclass
class Config:
    # In the last `late_window_hours` before a trip nobody is moved up
    # automatically; everyone waiting is emailed and the first to accept wins.
    late_window_hours: float = 24
    # Reminders go out `reminder_days` before the trip at `reminder_hour`
    # (club time).
    reminder_days: int = 2
    reminder_hour: int = 9
    # If a place is empty this many hours before the start, the trip's
    # contacts are emailed (once per trip).
    empty_place_alert_hours: float = 6
    # The club's time zone, used for reminder times and times in emails.
    timezone: str = "Europe/London"
    # Fallback address for organiser mail when a trip has no contacts.
    # Defaults to ORGANISER_EMAIL when not set.
    club_contact: str = ""
    club_name: str = "the walking club"
    login_url: str = "https://club.example/login"
    login_link_days: float = 7
    session_days: float = 90

    @property
    def tz(self):
        if ZoneInfo is None:
            return timezone.utc
        try:
            return ZoneInfo(self.timezone)
        except (ZoneInfoNotFoundError, ValueError):
            print(f"warning: unknown time zone {self.timezone!r}, using UTC",
                  file=sys.stderr)
            return timezone.utc


_NUMBER_FIELDS = {"late_window_hours", "empty_place_alert_hours",
                  "login_link_days", "session_days"}
_INT_FIELDS = {"reminder_days", "reminder_hour"}


def load_config(data_dir, environ=os.environ):
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    values = {}
    for path in (os.path.join(here, "config.json"),
                 os.path.join(data_dir, "config.json")):
        if os.path.exists(path):
            with open(path, encoding="utf-8") as handle:
                values.update(json.load(handle))

    known = {f.name for f in fields(Config)}
    unknown = sorted(set(values) - known)
    if unknown:
        raise SystemExit(f"config: unknown setting(s): {', '.join(unknown)}")
    for name, value in values.items():
        if name in _INT_FIELDS and (not isinstance(value, int) or isinstance(value, bool)):
            raise SystemExit(f"config: {name} must be a whole number")
        if name in _NUMBER_FIELDS and (not isinstance(value, (int, float))
                                       or isinstance(value, bool) or value < 0):
            raise SystemExit(f"config: {name} must be a non-negative number")
    config = Config(**values)
    if not 0 <= config.reminder_hour <= 23:
        raise SystemExit("config: reminder_hour must be between 0 and 23")
    if not config.club_contact:
        config.club_contact = environ.get("ORGANISER_EMAIL", "").strip().lower()
    return config
