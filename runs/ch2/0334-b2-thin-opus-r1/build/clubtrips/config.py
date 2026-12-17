"""Club settings.

Defaults live here. They can be overridden by `config.json` next to `server.py` and then by
`DATA_DIR/config.json` (later files win). Only the keys you want to change need to be given.
"""

import json
import logging
import os
from dataclasses import dataclass
from datetime import timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

log = logging.getLogger(__name__)

DEFAULTS = {
    # Club time zone, used for reminder times and for all times written in emails.
    "timezone": "Europe/London",
    # In the last this-many hours before a trip nobody is moved up automatically; instead
    # everyone waiting is emailed and the first to accept gets the place.
    "late_window_hours": 24,
    # Reminders go to people with a place this many days before the trip, at this hour (club time).
    "reminder_days": 2,
    "reminder_hour": 9,
    # If a place is still empty this many hours before the start, the trip's contacts are emailed.
    "empty_place_alert_hours": 6,
    # Where trip mail goes when a trip has no organiser contacts left. Defaults to ORGANISER_EMAIL.
    "club_contact": None,
    # Login links stay valid (and reusable) this long; sessions last this long.
    "login_link_days": 7,
    "session_days": 90,
    # Base of the link put in login emails; the token is added as ?token=...
    "login_url": "https://club.example/login",
    "club_name": "the walking club",
}

_NUMBER_KEYS = ("late_window_hours", "reminder_days", "reminder_hour",
                "empty_place_alert_hours", "login_link_days", "session_days")


@dataclass(frozen=True)
class Config:
    timezone_name: str
    tz: object
    late_window_hours: float
    reminder_days: int
    reminder_hour: int
    empty_place_alert_hours: float
    club_contact: str
    login_link_days: float
    session_days: float
    login_url: str
    club_name: str


def _read_json(path):
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object")
    return data


def load_config(data_dir, organiser_email=None, repo_dir=None):
    repo_dir = repo_dir or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    values = dict(DEFAULTS)
    for path in (os.path.join(repo_dir, "config.json"), os.path.join(data_dir, "config.json")):
        values.update({k: v for k, v in _read_json(path).items() if not k.startswith("_")})

    for key in _NUMBER_KEYS:
        if isinstance(values[key], bool) or not isinstance(values[key], (int, float)):
            raise ValueError(f"config value {key} must be a number")
    if not 0 <= values["reminder_hour"] <= 23:
        raise ValueError("config value reminder_hour must be between 0 and 23")

    try:
        tz = ZoneInfo(values["timezone"])
    except (ZoneInfoNotFoundError, ValueError):
        log.warning("Unknown time zone %r; using UTC", values["timezone"])
        tz = timezone.utc

    return Config(
        timezone_name=values["timezone"],
        tz=tz,
        late_window_hours=values["late_window_hours"],
        reminder_days=int(values["reminder_days"]),
        reminder_hour=int(values["reminder_hour"]),
        empty_place_alert_hours=values["empty_place_alert_hours"],
        club_contact=values["club_contact"] or organiser_email or "",
        login_link_days=values["login_link_days"],
        session_days=values["session_days"],
        login_url=values["login_url"],
        club_name=values["club_name"],
    )
