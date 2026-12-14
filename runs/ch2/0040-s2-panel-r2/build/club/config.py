"""Club settings from DATA_DIR/config.json, re-read whenever the file changes."""

import json
import sys
from zoneinfo import ZoneInfo

DEFAULTS = {
    "club_name": "Walking Club",
    "club_contact": "",  # empty means ORGANISER_EMAIL
    "site_url": "https://club.example",
    "timezone": "Europe/London",
    "late_window_hours": 24,
    "reminder_days": 2,
    "reminder_hour": 9,
    "max_guests": 1,
    "login_link_days": 7,
    "session_days": 90,
    "login_links_per_hour": 3,
    "mail_sender": "outbox",  # the MAIL_SENDER environment variable wins
}

# Lowest and highest allowed value of each numeric setting.
LIMITS = {
    "late_window_hours": (0, 24 * 60),
    "reminder_days": (0, 60),
    "reminder_hour": (0, 23),
    "max_guests": (0, 10),
    "login_link_days": (1, 365),
    "session_days": (1, 3650),
    "login_links_per_hour": (1, 1000),
}


def _check(key, value):
    if key in LIMITS:
        low, high = LIMITS[key]
        if type(value) is not int or not low <= value <= high:
            raise ValueError(f"{key} must be a whole number from {low} to {high}")
    elif not isinstance(value, str):
        raise ValueError(f"{key} must be text")
    elif key == "timezone":
        ZoneInfo(value)


class Config:
    def __init__(self, data_dir, fallback_contact):
        self.path = data_dir / "config.json"
        self.fallback_contact = fallback_contact
        self._seen = None
        self._values = dict(DEFAULTS)
        self._reload()

    def _reload(self):
        try:
            text = self.path.read_text(encoding="utf-8")
        except FileNotFoundError:
            text = "{}"
        except (OSError, UnicodeError) as error:
            print(f"warning: cannot read {self.path}: {error}", file=sys.stderr)
            return
        if text == self._seen:
            return
        self._seen = text
        try:
            given = json.loads(text)
            if not isinstance(given, dict):
                raise ValueError("it must hold a JSON object")
        except ValueError as error:
            print(f"warning: ignoring {self.path}: {error}", file=sys.stderr)
            return
        values = dict(DEFAULTS)
        for key, value in given.items():
            try:
                if key not in DEFAULTS:
                    raise ValueError(f"unknown setting {key!r}")
                _check(key, value)
                values[key] = value
            except (ValueError, KeyError, OSError) as error:
                # One typo must not stop the club, so the default is used.
                print(f"warning: {self.path}: {error}", file=sys.stderr)
        self._values = values

    def __getitem__(self, key):
        self._reload()
        if key == "club_contact":
            return self._values[key] or self.fallback_contact
        return self._values[key]

    @property
    def zone(self):
        return ZoneInfo(self["timezone"])

    def local_time(self, moment):
        """A time as people in the club read it, e.g. Saturday 1 May 2027 at 09:00."""
        local = moment.astimezone(self.zone)
        return f"{local:%A} {local.day} {local:%B %Y} at {local:%H:%M}"
