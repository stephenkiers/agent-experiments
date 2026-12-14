"""Club settings.

Read from config.json next to server.py, then from DATA_DIR/config.json, whose
values win. Changes take effect when the server is restarted.
"""
import json
from pathlib import Path
from zoneinfo import ZoneInfo

DEFAULTS = {
    "timezone": "Europe/London",
    "late_window_hours": 24,
    "reminder_days": 2,
    "reminder_hour": 9,
    "empty_place_alert_hours": 6,
    "club_contact": "",  # empty means ORGANISER_EMAIL
    "login_url": "https://club.example/login",
}

REPOSITORY_CONFIG = Path(__file__).resolve().parent.parent / "config.json"


def load(data_dir, organiser_email):
    settings = dict(DEFAULTS)
    for path in (REPOSITORY_CONFIG, Path(data_dir) / "config.json"):
        if not path.exists():
            continue
        values = json.loads(path.read_text(encoding="utf-8"))
        unknown = sorted(set(values) - set(DEFAULTS))
        if unknown:
            raise ValueError(f"{path}: unknown setting(s): {', '.join(unknown)}")
        settings.update(values)

    for name in ("late_window_hours", "reminder_days", "empty_place_alert_hours"):
        if not isinstance(settings[name], (int, float)) or settings[name] < 0:
            raise ValueError(f"{name} must be a number, 0 or more")
    if not isinstance(settings["reminder_days"], int):
        raise ValueError("reminder_days must be a whole number")
    if settings["reminder_hour"] not in range(24):
        raise ValueError("reminder_hour must be a whole hour from 0 to 23")

    settings["timezone"] = settings["timezone"] or DEFAULTS["timezone"]
    ZoneInfo(settings["timezone"])  # fail at start-up if it is misspelt
    settings["club_contact"] = settings["club_contact"] or organiser_email
    return settings
