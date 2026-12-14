"""Club settings: config.json beside server.py, overridden by DATA_DIR/config.json."""

import json
from dataclasses import dataclass, fields
from zoneinfo import ZoneInfo


@dataclass
class Config:
    timezone: str = "Europe/London"
    reminder_days: int = 2
    reminder_hour: int = 9
    late_window_hours: float = 24
    empty_place_alert_hours: float = 6
    club_contact: str = ""

    @property
    def zone(self):
        return ZoneInfo(self.timezone)


def load_config(code_dir, data_dir, organiser_email):
    values = {}
    for path in (code_dir / "config.json", data_dir / "config.json"):
        if path.exists():
            values.update(json.loads(path.read_text(encoding="utf-8")))

    unknown = set(values) - {f.name for f in fields(Config)}
    if unknown:
        raise SystemExit(f"Unknown setting(s) in config.json: {', '.join(sorted(unknown))}")

    config = Config(**values)
    config.zone  # fail at start-up, not at the first reminder, if the name is wrong
    if not 0 <= config.reminder_hour <= 23:
        raise SystemExit("reminder_hour must be between 0 and 23")
    # Without a club address, mail for a trip with no contacts goes to the first organiser.
    config.club_contact = config.club_contact or organiser_email
    return config
