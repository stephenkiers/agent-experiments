"""Club settings, kept in ``DATA_DIR/config.json`` and read once at start-up."""
import json
from dataclasses import dataclass
from pathlib import Path
from zoneinfo import ZoneInfo

from .errors import StartupError
from .validate import is_email

# name: (default, lowest, highest)
NUMBERS = {
    "late_window_hours": (24, 0, 24 * 14),
    "claim_hours": (24, 1, 24 * 14),
    "reminder_days": (2, 0, 60),
    "reminder_hour": (9, 0, 23),
    "guests_per_member": (1, 0, 1),
    "login_link_days": (7, 1, 90),
    "login_links_per_hour": (3, 1, 100),
    "session_days": (90, 1, 3650),
    "mail_retry_minutes": (15, 1, 24 * 60),
    "mail_retry_hours": (24, 0, 24 * 14),
}
TEXTS = {"timezone": "Europe/London", "club_contact": ""}
DEFAULTS = {**{name: spec[0] for name, spec in NUMBERS.items()}, **TEXTS}


@dataclass(frozen=True)
class Config:
    late_window_hours: int
    claim_hours: int
    reminder_days: int
    reminder_hour: int
    guests_per_member: int
    login_link_days: int
    login_links_per_hour: int
    session_days: int
    mail_retry_minutes: int
    mail_retry_hours: int
    club_contact: str
    zone: ZoneInfo


def load(data_dir):
    """Read the settings, creating the file with the defaults if it is missing."""
    path = Path(data_dir) / "config.json"
    if not path.exists():
        path.write_text(json.dumps(DEFAULTS, indent=2) + "\n")
    try:
        given = json.loads(path.read_text())
    except (OSError, ValueError) as error:
        raise StartupError(f"{path} cannot be read as JSON: {error}")
    if not isinstance(given, dict):
        raise StartupError(f"{path} must hold a JSON object")
    unknown = sorted(set(given) - set(DEFAULTS))
    if unknown:
        raise StartupError(f"{path} has unknown settings: {', '.join(unknown)}")
    values = {**DEFAULTS, **given}

    for name, (_, low, high) in NUMBERS.items():
        value = values[name]
        if type(value) is not int or not low <= value <= high:
            raise StartupError(
                f"{path}: {name} must be a whole number from {low} to {high}, not {value!r}")
    contact = values["club_contact"]
    if not isinstance(contact, str) or (contact.strip() and not is_email(contact.strip())):
        raise StartupError(f"{path}: club_contact must be an email address or empty")
    try:
        zone = ZoneInfo(values["timezone"])
    except Exception:
        raise StartupError(f"{path}: timezone {values['timezone']!r} is not a known time zone")

    return Config(club_contact=contact.strip(), zone=zone,
                  **{name: values[name] for name in NUMBERS})
