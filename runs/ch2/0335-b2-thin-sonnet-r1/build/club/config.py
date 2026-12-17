"""Club settings, read once at start-up from config.json."""
import json
from dataclasses import dataclass, fields
from pathlib import Path
from zoneinfo import ZoneInfo

CONFIG_FILE = Path(__file__).resolve().parent.parent / "config.json"


@dataclass(frozen=True)
class Config:
    timezone: str = "Europe/London"
    club_contact: str = ""  # empty means the first organiser's address
    late_window_hours: int = 24
    reminder_days: int = 2
    reminder_hour: int = 9
    empty_place_alert_hours: int = 6

    @property
    def zone(self):
        return ZoneInfo(self.timezone)


def load(path=CONFIG_FILE):
    """Read the config, refusing to start on a mistake rather than guessing."""
    values = json.loads(path.read_text()) if path.exists() else {}
    unknown = set(values) - {f.name for f in fields(Config)}
    if unknown:
        raise ValueError(f"unknown settings in {path}: {', '.join(sorted(unknown))}")
    values["timezone"] = values.get("timezone") or Config.timezone
    config = Config(**values)
    config.zone  # fails now if the time zone name is wrong
    for name in ("late_window_hours", "reminder_days", "reminder_hour",
                 "empty_place_alert_hours"):
        value = getattr(config, name)
        if type(value) is not int or value < 0:
            raise ValueError(f"{name} must be a whole number, 0 or more")
    if config.reminder_hour > 23:
        raise ValueError("reminder_hour must be between 0 and 23")
    return config
