"""Settings from DATA_DIR/config.json. Read once at start-up."""
import json
import math
from pathlib import Path
from zoneinfo import ZoneInfo

from .errors import StartupError

DEFAULTS = {
    "late_window_hours": 24,
    "signup_closes_hours": 0,  # 0: sign-ups stay open until the start
    "reminder_days": 2,
    "reminder_hour": 9,
    "timezone": "Europe/London",
    "guest_limit": 1,
    "login_link_days": 7,
    "session_days": 90,
    "login_links_per_hour": 3,
    "mail_retry_minutes": 5,
    "mail_retry_hours": 24,
    "club_contact": "",  # empty: the first organiser's address
}

# Allowed (lowest, highest) for each whole-number setting.
RANGES = {
    "late_window_hours": (0, 8760),
    "reminder_days": (0, 365),
    "reminder_hour": (0, 23),
    "guest_limit": (0, 1),
    "login_link_days": (1, 3650),
    "session_days": (1, 3650),
    "login_links_per_hour": (1, 1000),
    "mail_retry_minutes": (1, 1440),
    "mail_retry_hours": (1, 8760),
}


class Config:
    def __init__(self, values):
        self.__dict__.update(values)
        self.tz = ZoneInfo(values["timezone"])


def load_config(data_dir):
    path = Path(data_dir) / "config.json"
    if not path.exists():
        path.write_text(json.dumps(DEFAULTS, indent=2) + "\n", encoding="utf-8")
    try:
        given = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise StartupError(f"{path} could not be read: {error}")
    if not isinstance(given, dict):
        raise StartupError(f"{path} must hold a JSON object.")
    unknown = sorted(set(given) - set(DEFAULTS))
    if unknown:
        raise StartupError(f"{path} has unknown settings: {', '.join(unknown)}")
    values = {**DEFAULTS, **given}
    for name, (low, high) in RANGES.items():
        if type(values[name]) is not int or not low <= values[name] <= high:
            raise StartupError(f"{path}: {name} must be a whole number from {low} to {high}.")
    closes = values["signup_closes_hours"]
    # JSON also lets through true, NaN and Infinity, none of which is a number of hours.
    if (type(closes) not in (int, float) or (type(closes) is float and not math.isfinite(closes))
            or closes < 0):
        raise StartupError(f"{path}: signup_closes_hours must be a number, 0 or more.")
    if not isinstance(values["club_contact"], str):
        raise StartupError(f"{path}: club_contact must be an email address or empty.")
    try:
        return Config(values)
    except Exception:
        raise StartupError(f"{path}: timezone {values['timezone']!r} is not a known time zone.")
