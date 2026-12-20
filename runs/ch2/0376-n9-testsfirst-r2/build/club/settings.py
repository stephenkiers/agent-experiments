"""The committee's numbers, kept in DATA_DIR/config.json and read once at start."""
import json
import math
import re
from zoneinfo import ZoneInfo

# name: (default, smallest allowed, largest allowed)
NUMBERS = {
    "late_window_hours": (24, 0, 10_000),
    "reminder_days": (2, 0, 365),
    "reminder_hour": (9, 0, 23),
    "empty_place_alert_hours": (6, 0, 10_000),
    "contact_notice_days": (2, 0, 365),
    "guest_limit": (1, 0, 1),           # a booking holds one guest_name
    "login_link_days": (7, 1, 365),
    "session_days": (90, 1, 3650),
    "login_links_per_hour": (3, 1, 1000),
    "mail_retry_hours": (24, 0, 10_000),
}
DEFAULTS = {**{name: rule[0] for name, rule in NUMBERS.items()},
            "signup_closes_hours": 0, "timezone": "Europe/London", "club_contact": None}
EMAIL = re.compile(r"[^@\s,;<>\"]+@[^@\s,;<>\"]+\.[^@\s,;<>\"]+")


class StartupError(Exception):
    pass


def load(data_dir):
    path = data_dir / "config.json"
    if not path.exists():
        path.write_text(json.dumps(DEFAULTS, indent=2) + "\n")
    try:
        given = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as problem:
        raise StartupError(f"{path} cannot be read as JSON: {problem}")
    if not isinstance(given, dict):
        raise StartupError(f"{path} must hold a JSON object.")
    unknown = sorted(set(given) - set(DEFAULTS))
    if unknown:
        raise StartupError(f"{path} has unknown settings: {', '.join(unknown)}")
    config = {**DEFAULTS, **given}
    for name, (_, low, high) in NUMBERS.items():
        value = config[name]
        if type(value) is not int or not low <= value <= high:
            raise StartupError(f"{path}: {name} must be a whole number from {low} to {high}.")
    closes = config["signup_closes_hours"]     # may be a part of an hour, and has no top limit
    if (type(closes) not in (int, float) or closes < 0
            or (type(closes) is float and not math.isfinite(closes))):
        raise StartupError(f"{path}: signup_closes_hours must be a number, 0 or more.")
    try:
        config["zone"] = ZoneInfo(config["timezone"])
    except Exception:
        raise StartupError(f"{path}: timezone {config['timezone']!r} is not a known time zone.")
    contact = config["club_contact"]
    if contact is not None and not (isinstance(contact, str) and EMAIL.fullmatch(contact)):
        raise StartupError(f"{path}: club_contact must be an email address or null.")
    return config
