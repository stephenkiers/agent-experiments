"""DATA_DIR/config.json: the numbers and names the committee may change."""
import json
import logging
import os
import zoneinfo

from .errors import StartupError

DEFAULTS = {
    "club_name": "Walking Club",
    "club_contact": "",
    "site_url": "https://club.example",
    "timezone": "Europe/London",
    "late_window_hours": 24,
    "reminder_days": 2,
    "reminder_hour": 9,
    "guests_per_member": 1,
    "organiser_notice_hours": 48,
    "login_link_days": 7,
    "login_links_per_hour": 3,
    "session_days": 90,
    "mail_retry_hours": 24,
}

# Whole-number settings and the range each must be in.
RANGES = {
    "late_window_hours": (0, 720),
    "reminder_days": (1, 60),
    "reminder_hour": (0, 23),
    "guests_per_member": (0, 10),
    "organiser_notice_hours": (0, 720),
    "login_link_days": (1, 90),
    "login_links_per_hour": (1, 100),
    "session_days": (1, 3650),
    "mail_retry_hours": (1, 720),
}


class Config:
    def __init__(self, values, fallback_contact=""):
        self.values = values
        for key, value in values.items():
            setattr(self, key, value)
        self.tz = zoneinfo.ZoneInfo(values["timezone"])
        self.contact = values["club_contact"] or fallback_contact


def validate(given):
    """Return the full settings, or raise StartupError saying what is wrong."""
    if not isinstance(given, dict):
        raise StartupError("config.json must be a JSON object: { \"name\": value, ... }")
    unknown = sorted(set(given) - set(DEFAULTS))
    if unknown:
        raise StartupError(f"config.json has unknown settings: {', '.join(unknown)}")
    values = {**DEFAULTS, **given}
    for key, (low, high) in RANGES.items():
        if type(values[key]) is not int or not low <= values[key] <= high:
            raise StartupError(f"config.json: {key} must be a whole number from {low} to {high}")
    for key in ("club_name", "club_contact", "site_url", "timezone"):
        if not isinstance(values[key], str):
            raise StartupError(f"config.json: {key} must be text in quotes")
    try:
        zoneinfo.ZoneInfo(values["timezone"])
    except (zoneinfo.ZoneInfoNotFoundError, ValueError, OSError):
        raise StartupError(f"config.json: timezone {values['timezone']!r} is not a known "
                           "time zone (try Europe/London)") from None
    return values


def load(data_dir, organiser_email, imported=None):
    """Read config.json, creating it first if there is none."""
    path = os.path.join(data_dir, "config.json")
    if not os.path.exists(path):
        values = validate(imported or {**DEFAULTS, "club_contact": organiser_email})
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(values, handle, indent=2)
            handle.write("\n")
    elif imported:
        logging.warning("Keeping the settings already in %s, not the imported ones", path)
    try:
        with open(path, encoding="utf-8-sig") as handle:
            given = json.load(handle)
    except (OSError, ValueError) as problem:
        raise StartupError(f"cannot read {path}: {problem}") from None
    return Config(validate(given), organiser_email)
