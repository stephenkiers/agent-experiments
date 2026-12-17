"""DATA_DIR/config.json: the club's settings, read once at start-up."""
import json
import os
from dataclasses import dataclass
from zoneinfo import ZoneInfo

from . import emails
from .errors import StartupError


@dataclass(frozen=True)
class Config:
    timezone: ZoneInfo
    late_window_hours: int
    reminder_days: int
    reminder_hour: int
    guest_limit: int
    login_link_days: int
    session_days: int
    login_links_per_hour: int
    mail_retry_hours: int
    club_contact: str  # None if unset: see trips.reply_to()


# name: (default, lowest, highest). The upper limits only stop date arithmetic overflowing.
_WHOLE_NUMBERS = {
    "late_window_hours": (24, 0, 876000),
    "reminder_days": (2, 0, 36500),
    "reminder_hour": (9, 0, 23),
    "guest_limit": (1, 0, 1),
    "login_link_days": (7, 1, 36500),
    "session_days": (90, 1, 36500),
    "login_links_per_hour": (3, 1, 1000000),
    "mail_retry_hours": (24, 0, 876000),
}


def load(data_dir):
    """Read and check config.json. Raises StartupError naming the bad setting."""
    path = os.path.join(data_dir, "config.json")
    try:
        with open(path, encoding="utf-8-sig") as f:
            raw = json.load(f)
    except FileNotFoundError:
        raw = {}
    except (OSError, ValueError) as e:
        raise StartupError(f"config.json cannot be read as JSON: {e}")
    if not isinstance(raw, dict):
        raise StartupError("config.json must contain a JSON object")

    unknown = sorted(set(raw) - set(_WHOLE_NUMBERS) - {"timezone", "club_contact"})
    if unknown:
        raise StartupError(f"config.json: unknown setting {', '.join(unknown)}")

    values = {}
    for name, (default, low, high) in _WHOLE_NUMBERS.items():
        value = raw.get(name, default)
        # type() rather than isinstance(): true and false are not numbers here.
        if type(value) is not int or not low <= value <= high:
            raise StartupError(
                f"config.json: {name} must be a whole number from {low} to {high}, not {json.dumps(value)}")
        values[name] = value

    zone = raw.get("timezone", "Europe/London")
    try:
        values["timezone"] = ZoneInfo(zone)
    except Exception:  # ZoneInfo raises several unrelated types for bad names
        raise StartupError(f"config.json: timezone is not a known time zone: {json.dumps(zone)}")

    contact = None
    if "club_contact" in raw:
        contact = raw["club_contact"]
        if not emails.is_valid(contact):
            raise StartupError(f"config.json: club_contact must be one email address, not {json.dumps(contact)}")
        contact = emails.clean(contact)
    values["club_contact"] = contact
    return Config(**values)
