"""Club settings.

Read once at start-up from config.json beside server.py, then from
DATA_DIR/config.json if there is one (its values win).
"""

import json
from dataclasses import dataclass, fields
from pathlib import Path
from zoneinfo import ZoneInfo

SHIPPED = Path(__file__).resolve().parent.parent / "config.json"


@dataclass(frozen=True)
class Config:
    timezone: ZoneInfo
    late_window_hours: int = 24
    reminder_days: int = 2
    reminder_hour: int = 9
    empty_place_alert_hours: int = 6
    club_contact: str = ""


def load(data_dir, default_contact):
    values = {}
    for path in (SHIPPED, Path(data_dir) / "config.json"):
        if path.exists():
            values.update(json.loads(path.read_text(encoding="utf-8")))

    unknown = set(values) - {f.name for f in fields(Config)}
    if unknown:
        raise ValueError(f"unknown setting(s) in config: {', '.join(sorted(unknown))}")
    for name in ("late_window_hours", "reminder_days", "reminder_hour", "empty_place_alert_hours"):
        if name in values and (type(values[name]) is not int or values[name] < 0):
            raise ValueError(f"config: {name} must be a whole number, 0 or more")
    if values.get("reminder_hour", 9) > 23:
        raise ValueError("config: reminder_hour must be between 0 and 23")

    values["timezone"] = ZoneInfo(values.get("timezone") or "Europe/London")
    values["club_contact"] = values.get("club_contact") or default_contact
    return Config(**values)
