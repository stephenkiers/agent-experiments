"""Club settings, read once at start-up from config.json."""

import json
from dataclasses import dataclass, fields
from pathlib import Path
from zoneinfo import ZoneInfo

CONFIG_FILE = Path(__file__).resolve().parent.parent / "config.json"


@dataclass
class Config:
    timezone: str = "Europe/London"
    late_window_hours: int = 24
    reminder_days: int = 2
    reminder_hour: int = 9
    empty_place_alert_hours: int = 6
    club_contact: str = ""  # empty means ORGANISER_EMAIL

    @property
    def tz(self):
        return ZoneInfo(self.timezone)


def load(organiser_email, path=CONFIG_FILE):
    values = json.loads(path.read_text()) if path.exists() else {}
    unknown = set(values) - {f.name for f in fields(Config)}
    if unknown:
        raise SystemExit(f"Unknown settings in {path.name}: {', '.join(sorted(unknown))}")
    config = Config(**values)
    config.club_contact = config.club_contact or organiser_email
    config.tz  # fail at start-up, not at the first email, if the zone is wrong
    return config
