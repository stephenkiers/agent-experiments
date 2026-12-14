"""Club settings.

config.json in the repository root holds the club's settings. A config.json in
DATA_DIR, if there is one, overrides it key by key. Read once at start.
"""

import json
from dataclasses import dataclass, fields
from pathlib import Path
from zoneinfo import ZoneInfo

REPO_CONFIG = Path(__file__).resolve().parent.parent / "config.json"


@dataclass(frozen=True)
class Config:
    timezone: str = "Europe/London"
    late_window_hours: int = 24
    reminder_days: int = 2
    reminder_hour: int = 9
    empty_place_alert_hours: int = 6
    club_contact: str = ""  # empty means ORGANISER_EMAIL

    @property
    def zone(self):
        return ZoneInfo(self.timezone)


def load(data_dir, organiser_email):
    values = {}
    for path in (REPO_CONFIG, Path(data_dir) / "config.json"):
        if path.exists():
            values.update(json.loads(path.read_text(encoding="utf-8")))

    unknown = set(values) - {f.name for f in fields(Config)}
    if unknown:
        raise SystemExit(f"Unknown setting(s) in config.json: {', '.join(sorted(unknown))}")
    values["club_contact"] = values.get("club_contact") or organiser_email
    values["timezone"] = values.get("timezone") or "Europe/London"
    config = Config(**values)

    for name in ("late_window_hours", "reminder_days", "reminder_hour",
                 "empty_place_alert_hours"):
        value = getattr(config, name)
        if type(value) is not int or value < 0:
            raise SystemExit(f"config.json: {name} must be a whole number, 0 or more")
    if config.reminder_hour > 23:
        raise SystemExit("config.json: reminder_hour must be between 0 and 23")
    config.zone  # fail now, not later, if the time zone is misspelt
    return config
