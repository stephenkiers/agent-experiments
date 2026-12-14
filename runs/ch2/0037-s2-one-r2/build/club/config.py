"""Club settings, read once at start from config.json in the repository root."""
import json
from dataclasses import dataclass, fields
from pathlib import Path
from zoneinfo import ZoneInfo

PATH = Path(__file__).resolve().parent.parent / "config.json"


@dataclass(frozen=True)
class Config:
    timezone: ZoneInfo
    late_window_hours: float
    reminder_days: int
    reminder_hour: int
    empty_place_alert_hours: float
    club_contact: str


DEFAULTS = {
    "timezone": "Europe/London",
    "late_window_hours": 24,
    "reminder_days": 2,
    "reminder_hour": 9,
    "empty_place_alert_hours": 6,
    "club_contact": "",
}


def load(default_contact, path=PATH):
    values = dict(DEFAULTS)
    if path.exists():
        values.update(json.loads(path.read_text(encoding="utf-8")))
    unknown = set(values) - {f.name for f in fields(Config)}
    if unknown:
        raise ValueError(f"unknown settings in {path}: {', '.join(sorted(unknown))}")
    values["timezone"] = ZoneInfo(values["timezone"])
    values["club_contact"] = values["club_contact"] or default_contact
    if not 0 <= values["reminder_hour"] <= 23:
        raise ValueError("reminder_hour must be between 0 and 23")
    return Config(**values)
