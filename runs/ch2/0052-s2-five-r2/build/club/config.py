"""The club's settings.

Read at start-up from config.json beside server.py; a config.json in DATA_DIR,
if there is one, overrides it. Restart the server after changing either.
"""
import json
from dataclasses import dataclass, fields
from pathlib import Path
from zoneinfo import ZoneInfo


@dataclass(frozen=True)
class Config:
    timezone: str = "Europe/London"
    reminder_days: int = 2
    reminder_hour: int = 9
    late_window_hours: float = 24
    empty_place_alert_hours: float = 6

    @property
    def tz(self):
        return ZoneInfo(self.timezone)


def load(*paths: Path) -> Config:
    values = {}
    for path in paths:
        if path.exists():
            values.update(json.loads(path.read_text(encoding="utf-8")))
    unknown = set(values) - {f.name for f in fields(Config)}
    if unknown:
        raise ValueError(f"Unknown setting(s) in config.json: {', '.join(sorted(unknown))}")
    config = Config(**values)
    config.tz  # fail now, not at the first email, if the zone name is wrong
    if not 0 <= config.reminder_hour <= 23:
        raise ValueError("reminder_hour must be between 0 and 23")
    return config
