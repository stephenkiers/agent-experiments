"""DATA_DIR/config.json: the numbers the committee may want to change. Read once, at start."""
import json
from pathlib import Path
from zoneinfo import ZoneInfo

from .members import clean_email

DEFAULTS = {
    "club_name": "Walking Club",
    "club_contact": "",          # replies go here when a trip has no contacts left
    "timezone": "Europe/London",
    "site_url": "https://club.example",
    "late_window_hours": 24,     # freed places are offered, not given, this close to a trip
    "reminder_days": 2,          # reminder goes this many days before...
    "reminder_hour": 9,          # ...at this hour, club time
    "guests_per_member": 1,      # 0 or 1
    "login_link_days": 7,
    "login_links_per_hour": 3,
    "session_days": 90,
    "mail_retry_hours": 24,
    "mail_sender": "file",       # the MAIL_SENDER environment variable overrides this
}

WHOLE_NUMBERS = {  # setting: (lowest, highest)
    "late_window_hours": (0, 720),
    "reminder_days": (1, 60),
    "reminder_hour": (0, 23),
    "guests_per_member": (0, 1),
    "login_link_days": (1, 365),
    "login_links_per_hour": (1, 1000),
    "session_days": (1, 3650),
    "mail_retry_hours": (0, 720),
}


class BadConfig(Exception):
    pass


def load(data_dir):
    path = Path(data_dir) / "config.json"
    if not path.exists():
        path.write_text(json.dumps(DEFAULTS, indent=2) + "\n")
    try:
        given = json.loads(path.read_text(encoding="utf-8-sig"))
    except (ValueError, OSError) as error:
        raise BadConfig(f"{path} could not be read as JSON: {error}")
    if not isinstance(given, dict):
        raise BadConfig(f"{path} must contain a JSON object")
    unknown = sorted(set(given) - set(DEFAULTS))
    if unknown:
        raise BadConfig(f"{path}: unknown setting {', '.join(unknown)}")
    config = {**DEFAULTS, **given}

    for name, (low, high) in WHOLE_NUMBERS.items():
        value = config[name]
        if type(value) is not int or not low <= value <= high:
            raise BadConfig(f"{path}: {name} must be a whole number from {low} to {high}")
    for name in ("club_name", "club_contact", "timezone", "site_url", "mail_sender"):
        if not isinstance(config[name], str):
            raise BadConfig(f"{path}: {name} must be text")
    if config["club_contact"].strip():
        config["club_contact"] = clean_email(config["club_contact"])
        if not config["club_contact"]:
            raise BadConfig(f"{path}: club_contact must be an email address or empty")
    else:
        config["club_contact"] = ""
    try:
        config["zone"] = ZoneInfo(config["timezone"])
    except Exception:
        raise BadConfig(f"{path}: timezone {config['timezone']!r} is not a known time zone")
    return config
