"""Club settings.

Defaults live here. They can be overridden by `config.json` next to `server.py`
and then by `DATA_DIR/config.json` (later files win). Settings are read once at
start-up; restart the server after editing them.
"""

import json
import os
import sys
from zoneinfo import ZoneInfo

DEFAULTS = {
    # The club's own time zone. Email times and the reminder hour use it.
    "timezone": "Europe/London",
    # In the last this-many hours before a trip nobody is moved up from the
    # waiting list automatically; instead everyone who fits is emailed and the
    # first to accept gets the place.
    "late_window_hours": 24,
    # Reminders go out this many days before the trip, at this hour (club time).
    "reminder_days": 2,
    "reminder_hour": 9,
    # If a place is still empty this many hours before the start, the trip's
    # contacts are emailed (once per trip).
    "empty_place_alert_hours": 6,
    # Where trip alerts go when a trip has no contacts left. Defaults to the
    # ORGANISER_EMAIL address when not set.
    "club_contact": None,
    # How long an emailed login link works (it may be used more than once).
    "login_link_days": 7,
    # How long a member stays logged in.
    "session_days": 90,
    # The address put in login emails; the token is appended as ?token=...
    "login_url": "https://club.example/login",
    # Used to sign emails.
    "club_name": "The Walking Club",
}

_NUMBERS = ("late_window_hours", "reminder_days", "reminder_hour",
            "empty_place_alert_hours", "login_link_days", "session_days")


def load_config(repo_dir, data_dir, organiser_email=None):
    config = dict(DEFAULTS)
    for path in (os.path.join(repo_dir, "config.json"),
                 os.path.join(data_dir, "config.json")):
        if not os.path.exists(path):
            continue
        with open(path, encoding="utf-8") as f:
            overrides = json.load(f)
        if not isinstance(overrides, dict):
            raise ValueError(f"{path} must hold a JSON object")
        for key in overrides:
            if key not in DEFAULTS:
                print(f"warning: unknown setting {key!r} in {path}", file=sys.stderr)
        config.update(overrides)

    for key in _NUMBERS:
        value = config[key]
        if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
            raise ValueError(f"setting {key!r} must be a number of zero or more")
    if not 0 <= config["reminder_hour"] <= 23 or int(config["reminder_hour"]) != config["reminder_hour"]:
        raise ValueError("setting 'reminder_hour' must be a whole hour from 0 to 23")
    ZoneInfo(config["timezone"])  # fail at start-up, not at the first email
    if not config["club_contact"]:
        config["club_contact"] = organiser_email or None
    return config
