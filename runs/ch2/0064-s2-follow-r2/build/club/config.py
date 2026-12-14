"""Club settings: config.json in the repository, overridden by DATA_DIR/config.json."""

import json
import os
from dataclasses import dataclass, fields
from zoneinfo import ZoneInfo

REPOSITORY_CONFIG = os.path.join(os.path.dirname(os.path.dirname(__file__)), "config.json")


@dataclass(frozen=True)
class Config:
    timezone: str = "Europe/London"
    reminder_days: int = 2
    reminder_hour: int = 9
    late_window_hours: float = 24
    empty_place_alert_hours: float = 6
    club_contact: str = ""  # empty means ORGANISER_EMAIL

    @property
    def zone(self):
        return ZoneInfo(self.timezone)


def load(data_dir):
    values = {}
    for path in (REPOSITORY_CONFIG, os.path.join(data_dir, "config.json")):
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                values.update(json.load(f))
    unknown = set(values) - {f.name for f in fields(Config)}
    if unknown:
        raise ValueError(f"Unknown config settings: {', '.join(sorted(unknown))}")
    config = Config(**values)
    config.zone  # fail at start-up, not at the first email
    if not 0 <= config.reminder_hour <= 23:
        raise ValueError("reminder_hour must be from 0 to 23")
    return config
