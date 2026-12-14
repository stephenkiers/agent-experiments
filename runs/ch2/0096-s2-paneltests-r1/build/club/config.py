"""DATA_DIR/config.json: the numbers and names the committee may change. Read once, at start."""

import json
import os
from zoneinfo import ZoneInfo

from .errors import StartupError

DEFAULTS = {
    "late_window_hours": 24,
    "claim_hours": 24,
    "reminder_days": 2,
    "reminder_hour": 9,
    "timezone": "Europe/London",
    "club_contact": "",
}
# setting: (lowest, highest) whole number allowed
NUMBERS = {
    "late_window_hours": (0, 24 * 14),
    "claim_hours": (1, 24 * 14),
    "reminder_days": (0, 60),
    "reminder_hour": (0, 23),
}


def load(data_dir):
    """Return the settings, writing the standard file first if there is none."""
    path = os.path.join(data_dir, "config.json")
    if not os.path.exists(path):
        with open(path + ".tmp", "w", encoding="utf-8") as handle:
            json.dump(DEFAULTS, handle, indent=2)
        os.replace(path + ".tmp", path)
    try:
        with open(path, encoding="utf-8") as handle:
            given = json.load(handle)
    except (OSError, ValueError) as problem:
        raise StartupError(f"{path} cannot be read as JSON: {problem}") from None
    if not isinstance(given, dict):
        raise StartupError(f"{path} must hold one JSON object.")

    unknown = sorted(set(given) - set(DEFAULTS))
    if unknown:
        raise StartupError(f"{path} has a setting that is not known: {', '.join(unknown)}")
    settings = {**DEFAULTS, **given}
    for name, (low, high) in NUMBERS.items():
        value = settings[name]
        if type(value) is not int or not low <= value <= high:
            raise StartupError(
                f"{name} in {path} must be a whole number from {low} to {high}, not {value!r}.")
    try:
        settings["zone"] = ZoneInfo(settings["timezone"])
    except Exception:
        raise StartupError(f"timezone in {path} is not a known time zone: "
                           f"{settings['timezone']!r}") from None
    contact = settings["club_contact"]
    if not isinstance(contact, str) or (contact.strip() and "@" not in contact):
        raise StartupError(f"club_contact in {path} must be an email address or empty.")
    settings["club_contact"] = contact.strip()
    return settings
