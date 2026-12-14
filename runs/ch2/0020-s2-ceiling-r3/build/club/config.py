"""The club's own values, read once at start from DATA_DIR/config.json."""
import json
import os
import zoneinfo

from .errors import StartupError

DEFAULTS = {
    "club_name": "Walking Club",
    "timezone": "Europe/London",
    "reminder_days": 2,
    "reminder_hour": 9,
    "late_window_hours": 24,
    "guest_limit": 1,
    "empty_place_alert_hours": 6,
    "claim_hours": 24,
    "club_contact": None,  # falls back to ORGANISER_EMAIL
}

# Largest sensible value for each number.
LIMITS = {
    "reminder_days": 365,
    "reminder_hour": 23,
    "late_window_hours": 8760,
    "guest_limit": 20,
    "empty_place_alert_hours": 8760,
    "claim_hours": 8760,
}


def load(data_dir, fallback_contact):
    path = os.path.join(data_dir, "config.json")
    given = {}
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as f:
                given = json.load(f)
        except (OSError, ValueError) as e:
            raise StartupError(f"Cannot read {path}: {e}")
        if not isinstance(given, dict):
            raise StartupError(f"{path} must hold a JSON object.")

    unknown = sorted(set(given) - set(DEFAULTS))
    if unknown:
        raise StartupError(f"{path} has settings that do not exist: {', '.join(unknown)}")

    config = {**DEFAULTS, **given}
    for key, most in LIMITS.items():
        value = config[key]
        if type(value) is not int or not 0 <= value <= most:
            raise StartupError(f"{path}: {key} must be a whole number from 0 to {most}.")
    if not isinstance(config["club_name"], str) or not config["club_name"].strip():
        raise StartupError(f"{path}: club_name must be some text.")

    if config["club_contact"] is None:
        config["club_contact"] = fallback_contact
    contact = config["club_contact"]
    if contact and (not isinstance(contact, str) or "@" not in contact):
        raise StartupError(f"{path}: club_contact must be an email address.")

    try:
        config["zone"] = zoneinfo.ZoneInfo(config["timezone"])
    except Exception:
        raise StartupError(f"{path}: unknown timezone {config['timezone']!r}.")
    return config
