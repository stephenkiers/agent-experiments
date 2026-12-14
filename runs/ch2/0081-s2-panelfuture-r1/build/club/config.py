"""Settings from DATA_DIR/config.json. Changes take effect after a restart."""
import json
import os
from pathlib import Path
from zoneinfo import ZoneInfo

from .files import write_atomically

DEFAULTS = {
    "timezone": "Europe/London",
    "late_window_hours": 24,
    "reminder_days": 2,
    "reminder_hour": 9,
    "max_guests": 1,
    "login_link_days": 7,
    "login_links_per_hour": 3,
    "session_days": 90,
    "mail_retry_hours": 24,
    "club_contact": "",
    "mail_sender": "outbox",
    "auth": "link",
}
# Settings that can also be given as environment variables, which win.
ENVIRONMENT = {"mail_sender": "MAIL_SENDER", "auth": "AUTH"}


class Config:
    def __init__(self, values):
        self.values = values
        for key, value in values.items():
            setattr(self, key, value)
        for name, variable in ENVIRONMENT.items():
            if os.environ.get(variable):
                setattr(self, name, os.environ[variable])
        self.zone = ZoneInfo(self.timezone)


def load(data_dir, initial=None):
    """Read config.json, creating it first (from `initial` and the defaults) if missing."""
    path = Path(data_dir) / "config.json"
    if not path.exists():
        values = {**DEFAULTS, **(initial or {})}
        write_atomically(path, json.dumps(values, indent=2) + "\n")
    try:
        written = json.loads(path.read_text(encoding="utf-8-sig"))
        values = {**DEFAULTS, **written}
        for key, default in DEFAULTS.items():
            if type(values[key]) is not type(default):
                raise ValueError(f"{key} should be a {'number' if type(default) is int else 'text'}")
            if type(default) is int and values[key] < 0:
                raise ValueError(f"{key} cannot be negative")
        if values["reminder_hour"] > 23:
            raise ValueError("reminder_hour is an hour of the day, 0 to 23")
        for unknown in sorted(set(written) - set(DEFAULTS)):
            print(f"warning: unknown setting {unknown!r} in {path}", flush=True)
        return Config(values)
    except (ValueError, TypeError, KeyError) as error:
        raise SystemExit(f"cannot use {path}: {error}")
