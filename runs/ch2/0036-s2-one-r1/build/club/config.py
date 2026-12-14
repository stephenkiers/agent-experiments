"""Settings the club can change, read once at start-up from config.json."""

import json
from dataclasses import dataclass
from pathlib import Path
from zoneinfo import ZoneInfo

CONFIG_FILE = Path(__file__).resolve().parent.parent / "config.json"


@dataclass(frozen=True)
class Config:
    timezone: ZoneInfo
    late_window_hours: float
    reminder_days: int
    reminder_hour: int
    empty_place_alert_hours: float
    club_contact: str


def load(default_contact, path=CONFIG_FILE):
    values = json.loads(path.read_text("utf-8")) if path.exists() else {}
    config = Config(
        timezone=ZoneInfo(values.get("timezone") or "Europe/London"),
        late_window_hours=float(values.get("late_window_hours", 24)),
        reminder_days=int(values.get("reminder_days", 2)),
        reminder_hour=int(values.get("reminder_hour", 9)),
        empty_place_alert_hours=float(values.get("empty_place_alert_hours", 6)),
        club_contact=values.get("club_contact") or default_contact,
    )
    if not 0 <= config.reminder_hour <= 23:
        raise ValueError("reminder_hour must be between 0 and 23")
    if min(config.late_window_hours, config.reminder_days, config.empty_place_alert_hours) < 0:
        raise ValueError("hours and days in the config cannot be negative")
    return config
