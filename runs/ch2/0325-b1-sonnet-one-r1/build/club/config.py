"""Settings from DATA_DIR/config.json and the environment, checked at start-up."""
import json
import logging
from dataclasses import dataclass, fields
from pathlib import Path
from zoneinfo import ZoneInfo

from .errors import StartupError

log = logging.getLogger("club")


@dataclass
class Config:
    late_window_hours: int = 24
    reminder_days: int = 2
    reminder_hour: int = 9
    timezone: str = "Europe/London"
    club_contact: str = ""
    guest_limit: int = 1
    login_link_days: int = 7
    session_days: int = 90
    login_links_per_hour: int = 3
    mail_retry_hours: int = 24

    @property
    def zone(self):
        return ZoneInfo(self.timezone)


# name: (lowest, highest) for the whole-number settings
_RANGES = {
    "late_window_hours": (0, 24 * 365),
    "reminder_days": (0, 365),
    "reminder_hour": (0, 23),
    "guest_limit": (0, 1),
    "login_link_days": (1, 365),
    "session_days": (1, 3650),
    "login_links_per_hour": (1, 1000),
    "mail_retry_hours": (0, 24 * 365),
}


def load(data_dir):
    path = Path(data_dir) / "config.json"
    if not path.exists():
        return Config()
    try:
        raw = json.loads(path.read_text(encoding="utf-8-sig"))
        if not isinstance(raw, dict):
            raise ValueError("it must be a JSON object")
    except (OSError, ValueError) as error:
        raise StartupError(f"config.json cannot be read: {error}")

    known = {field.name for field in fields(Config)}
    for name in sorted(set(raw) - known):
        log.warning("config.json: ignoring unknown setting %r", name)
    values = {name: value for name, value in raw.items() if name in known}

    for name, (low, high) in _RANGES.items():
        if name in values:
            value = values[name]
            if type(value) is not int or not low <= value <= high:
                raise StartupError(f"setting {name} must be a whole number from {low} to {high}")
    if "timezone" in values:
        try:
            ZoneInfo(values["timezone"])
        except Exception:
            raise StartupError("setting timezone must be a time zone name such as Europe/London")
    contact = values.get("club_contact")
    if contact in (None, ""):
        values.pop("club_contact", None)
    elif not isinstance(contact, str) or "@" not in contact or any(c.isspace() for c in contact.strip()):
        raise StartupError("setting club_contact must be one email address")
    else:
        values["club_contact"] = contact.strip()
    return Config(**values)
