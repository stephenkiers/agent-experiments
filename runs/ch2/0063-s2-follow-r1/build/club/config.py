"""Club settings.

Defaults live here. `config.json` next to server.py overrides them, and
`DATA_DIR/config.json` overrides both. Settings are read once, at start-up.
"""

import json
from dataclasses import dataclass, fields
from pathlib import Path
from zoneinfo import ZoneInfo

REPOSITORY = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Config:
    timezone: str = "Europe/London"
    late_window_hours: float = 24  # no automatic move-ups this close to a trip
    claim_hours: float = 24  # how long a single-place offer to a pair stays open
    reminder_days: int = 2  # reminder goes this many days before the trip...
    reminder_hour: int = 9  # ...at this hour, club time
    empty_place_alert_hours: float = 6
    club_contact: str | None = None  # defaults to ORGANISER_EMAIL

    @property
    def zone(self):
        return ZoneInfo(self.timezone)


def load(data_dir, organiser_email):
    values = {"club_contact": None}
    for path in (REPOSITORY / "config.json", data_dir / "config.json"):
        if path.exists():
            values.update(json.loads(path.read_text(encoding="utf-8")))
    unknown = set(values) - {f.name for f in fields(Config)}
    if unknown:
        raise ValueError(f"unknown settings in config.json: {', '.join(sorted(unknown))}")
    values["club_contact"] = values["club_contact"] or organiser_email
    config = Config(**values)
    config.zone  # fail now, not at the first email, if the zone is misspelt
    if not 0 <= config.reminder_hour <= 23:
        raise ValueError("reminder_hour must be between 0 and 23")
    return config
