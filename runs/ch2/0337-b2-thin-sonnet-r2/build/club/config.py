"""Club settings, read once at start-up from config.json."""
import json
from dataclasses import dataclass, fields
from pathlib import Path
from zoneinfo import ZoneInfo

CONFIG_FILE = Path(__file__).resolve().parent.parent / "config.json"


@dataclass(frozen=True)
class Config:
    timezone: str = "Europe/London"
    late_window_hours: int = 24
    reminder_days: int = 2
    reminder_hour: int = 9
    empty_place_alert_hours: int = 6
    # Gets the empty-place email when a trip has no contacts left.
    # If not set, the first organiser (ORGANISER_EMAIL) is used.
    club_contact: str | None = None

    @property
    def zone(self):
        return ZoneInfo(self.timezone)


def load(path=CONFIG_FILE):
    """Return the settings; anything left out of the file takes its default."""
    values = json.loads(path.read_text("utf-8")) if path.exists() else {}
    unknown = set(values) - {f.name for f in fields(Config)}
    if unknown:
        raise SystemExit(f"Unknown settings in {path}: {', '.join(sorted(unknown))}")
    config = Config(**{k: v for k, v in values.items() if v is not None})
    config.zone  # fail now, not at the first email, if the time zone is wrong
    if not 0 <= config.reminder_hour <= 23:
        raise SystemExit("reminder_hour must be from 0 to 23")
    return config
