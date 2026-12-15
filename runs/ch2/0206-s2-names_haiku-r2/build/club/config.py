"""Club settings, kept in DATA_DIR/config.json.

The file is created with the agreed numbers the first time the server starts.
It is read once at start-up, so a change takes effect after a restart. A
mistake in it stops the server from starting, and the message says what is wrong.
"""

import json
import os
import re
from dataclasses import asdict, dataclass, fields
from typing import Optional
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .errors import StartupError

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

# Whole-number settings and the smallest value each may take.
_MINIMUM = {
    "login_link_days": 1,
    "session_days": 1,
    "login_links_per_hour": 1,
    "late_window_hours": 0,
    "reminder_days": 0,
    "contact_notice_days": 0,
    "empty_place_alert_hours": 0,
    "mail_retry_hours": 1,
}


@dataclass(frozen=True)
class Config:
    """Every number the committee may want to change. Defaults are the agreed values."""

    login_url: str = "https://club.example/login"
    login_link_days: int = 7
    session_days: int = 90
    login_links_per_hour: int = 3
    guest_limit: int = 1
    late_window_hours: int = 24
    reminder_days: int = 2
    reminder_hour: int = 9
    timezone: str = "Europe/London"
    contact_notice_days: int = 2
    empty_place_alert_hours: int = 6
    mail_retry_hours: int = 24
    club_contact: Optional[str] = None


def load_config(data_dir):
    """Read DATA_DIR/config.json, creating it with the defaults if it is missing."""
    path = os.path.join(data_dir, "config.json")
    defaults = Config()
    if not os.path.exists(path):
        _write_defaults(path, defaults)
        return defaults

    try:
        with open(path, encoding="utf-8") as handle:
            raw = json.load(handle)
    except (OSError, ValueError) as exc:
        raise StartupError(f"config.json could not be read: {exc}") from exc
    if not isinstance(raw, dict):
        raise StartupError("config.json must hold a JSON object, like the one the server creates.")

    known = {field.name for field in fields(Config)}
    problems = [f'"{key}" is not a setting the server knows' for key in raw if key not in known]
    values = asdict(defaults)
    values.update({key: value for key, value in raw.items() if key in known})
    problems.extend(_check(values))
    if problems:
        raise StartupError("config.json has mistakes:\n  " + "\n  ".join(problems))
    return Config(**values)


def _write_defaults(path, defaults):
    try:
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(asdict(defaults), handle, indent=2)
            handle.write("\n")
    except OSError as exc:
        raise StartupError(f"config.json could not be created: {exc}") from exc


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _check(values):
    problems = []
    for name, minimum in _MINIMUM.items():
        value = values[name]
        if not _is_int(value) or value < minimum:
            problems.append(f'"{name}" must be a whole number, {minimum} or more (it is {value!r})')
    if not _is_int(values["guest_limit"]) or values["guest_limit"] not in (0, 1):
        problems.append(f'"guest_limit" must be 0 or 1 (it is {values["guest_limit"]!r})')
    hour = values["reminder_hour"]
    if not _is_int(hour) or not 0 <= hour <= 23:
        problems.append(f'"reminder_hour" must be a whole number from 0 to 23 (it is {hour!r})')
    url = values["login_url"]
    if not isinstance(url, str) or not re.match(r"^https?://", url):
        problems.append('"login_url" must start with http:// or https://')
    zone = values["timezone"]
    try:
        ZoneInfo(zone)
    except (ZoneInfoNotFoundError, ValueError, TypeError):
        problems.append(f'"timezone" is not a time zone this computer knows (it is {zone!r}), '
                        'for example "Europe/London"')
    contact = values["club_contact"]
    if contact is not None and (not isinstance(contact, str) or not EMAIL_RE.match(contact)):
        problems.append('"club_contact" must be an email address or null')
    return problems
