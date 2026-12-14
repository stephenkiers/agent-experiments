"""Club settings, read once at start-up from config.json beside server.py."""
import json
from dataclasses import dataclass, fields
from pathlib import Path
from zoneinfo import ZoneInfo

CONFIG_FILE = Path(__file__).resolve().parent.parent / "config.json"


@dataclass(frozen=True)
class Config:
    timezone: str = "Europe/London"   # used for times in emails and for reminder_hour
    late_window_hours: int = 24       # freed places are offered, not given, this close to the start
    reminder_days: int = 2            # reminders go this many days before the trip...
    reminder_hour: int = 9            # ...at this hour, club time
    site_url: str = "https://club.example"

    @property
    def zone(self):
        return ZoneInfo(self.timezone)


def load(path=CONFIG_FILE):
    values = json.loads(path.read_text()) if path.exists() else {}
    unknown = set(values) - {f.name for f in fields(Config)}
    if unknown:
        raise ValueError(f"unknown settings in {path}: {', '.join(sorted(unknown))}")
    config = Config(**values)
    config.zone  # fail at start-up, not at the first email, if the zone is misspelt
    return config
