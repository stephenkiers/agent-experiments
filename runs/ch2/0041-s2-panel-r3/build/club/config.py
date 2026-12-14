"""The committee's settings, kept in DATA_DIR/config.json and re-read when changed."""
import json
import logging
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

log = logging.getLogger("club")

DEFAULTS = {
    "timezone": "Europe/London",
    "club_contact": "committee@club.example",
    "site_url": "https://club.example",
    "late_window_hours": 24,
    "reminder_days": 2,
    "reminder_hour": 9,
    "max_guests": 1,
    "login_link_days": 7,
    "session_days": 90,
    "login_links_per_hour": 3,
}


def _valid(key, value):
    default = DEFAULTS[key]
    if isinstance(default, int):
        if not isinstance(value, int) or isinstance(value, bool) or value < 0:
            return False
        return value <= {"reminder_hour": 23, "reminder_days": 365}.get(key, 100_000)
    if not isinstance(value, str) or not value.strip():
        return False
    if key == "timezone":
        try:
            ZoneInfo(value)
        except Exception:
            return False
    return True


class Settings(dict):
    def __getattr__(self, key):
        try:
            return self[key]
        except KeyError:
            raise AttributeError(key)

    def local(self, timestamp):
        return datetime.fromtimestamp(timestamp, ZoneInfo(self.timezone))

    def reminder_time(self, starts_at):
        """reminder_hour, club time, reminder_days before the day of the trip."""
        day = self.local(starts_at).date() - timedelta(days=self.reminder_days)
        return datetime(day.year, day.month, day.day, self.reminder_hour,
                        tzinfo=ZoneInfo(self.timezone)).timestamp()


class Config:
    def __init__(self, data_dir):
        self.path = Path(data_dir) / "config.json"
        if not self.path.exists():
            self.path.write_text(json.dumps(DEFAULTS, indent=2) + "\n")
        self._text = None
        self._settings = self._parse(self.path.read_text())  # a broken file stops start-up

    def _parse(self, text):
        raw = json.loads(text)
        if not isinstance(raw, dict):
            raise ValueError("config.json must hold a JSON object")
        settings = Settings(DEFAULTS)
        for key, value in raw.items():
            if key not in DEFAULTS:
                log.warning("config.json: unknown setting %r ignored", key)
            elif _valid(key, value):
                settings[key] = value
            else:
                log.warning("config.json: bad value for %r, using %r", key, DEFAULTS[key])
        self._text = text
        return settings

    def current(self):
        try:
            text = self.path.read_text()
            if text != self._text:
                self._settings = self._parse(text)
        except (OSError, ValueError) as error:
            log.warning("config.json unreadable, keeping previous settings: %s", error)
        return self._settings
