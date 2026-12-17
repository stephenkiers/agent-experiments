"""Club settings.

Read at start-up from config.json in the repository, then from
DATA_DIR/config.json if there is one (so a deployment can override settings
without editing the code).
"""

import json
import os
from dataclasses import dataclass, fields
from zoneinfo import ZoneInfo

REPO_CONFIG = os.path.join(os.path.dirname(os.path.dirname(__file__)), "config.json")


@dataclass
class Config:
    timezone: str = "Europe/London"
    late_window_hours: float = 24
    reminder_days: int = 2
    reminder_hour: int = 9
    empty_place_alert_hours: float = 6
    club_contact: str = ""

    @property
    def tz(self):
        return ZoneInfo(self.timezone)


def load(data_dir):
    values = {}
    for path in (REPO_CONFIG, os.path.join(data_dir, "config.json")):
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                values.update(json.load(f))
    unknown = set(values) - {f.name for f in fields(Config)}
    if unknown:
        raise ValueError(f"Unknown settings in config: {', '.join(sorted(unknown))}")
    config = Config(**values)
    config.tz  # fail at start-up, not at the first email, if the zone is wrong
    if not 0 <= config.reminder_hour <= 23:
        raise ValueError("reminder_hour must be between 0 and 23")
    return config
