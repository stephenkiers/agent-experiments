"""Settings the committee may change, kept in DATA_DIR/config.json.

The server will not start with a file it cannot use. The file is read again each
time it is needed, so edits apply without a restart; after a bad edit the last
good settings stay in force and the problem is reported to the organisers.
"""
from __future__ import annotations

import json
import logging
import time
from dataclasses import asdict, dataclass, fields
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from . import limits
from .errors import SettingsError
from .fields import is_email
from .senders import find_sender


@dataclass(frozen=True)
class Config:
    timezone: str = "Europe/London"
    club_contact: str = ""           # replies go here when a trip has no contacts
    late_window_hours: int = 24      # freed places are offered, not given, this close to a trip
    reminder_days: int = 2
    reminder_hour: int = 9
    guests_per_member: int = 1
    login_link_days: int = 7
    login_links_per_hour: int = 3
    session_days: int = 90
    site_url: str = "https://club.example"
    mail_sender: str = "file"        # the MAIL_SENDER environment variable overrides this

    @property
    def zone(self) -> ZoneInfo:
        return ZoneInfo(self.timezone)


RANGES = {
    "late_window_hours": (0, 24 * 30),
    "reminder_days": (0, 60),
    "reminder_hour": (0, 23),
    "guests_per_member": (0, 20),
    "login_link_days": (1, 365),
    "login_links_per_hour": (1, 1000),
    "session_days": (1, 3650),
}


def write_default(path: Path) -> None:
    """Raises OSError if the file cannot be written."""
    if not path.exists():
        defaults = asdict(Config())
        del defaults["mail_sender"]
        path.write_text(json.dumps(defaults, indent=2) + "\n")


def load(path: Path) -> Config:
    """Read and check every setting. Raises SettingsError naming what is wrong."""
    try:
        raw = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as error:
        raise SettingsError(f"cannot read {path}: {error}") from error
    if not isinstance(raw, dict):
        raise SettingsError(f"{path} must be a JSON object")
    if "MAIL_SENDER" in raw:
        raw["mail_sender"] = raw.pop("MAIL_SENDER")
    known = {field.name: type(field.default) for field in fields(Config)}
    for name, value in raw.items():
        if name not in known:
            raise SettingsError(f"{path}: there is no setting called {name!r}")
        if type(value) is not known[name]:
            raise SettingsError(f"{path}: {name} is the wrong kind of value: {value!r}")
        problem = _problem(name, value)
        if problem:
            raise SettingsError(f"{path}: {name} {problem}: {value!r}")
    return Config(**raw)


def _problem(name: str, value: Any) -> str:
    if name in RANGES:
        low, high = RANGES[name]
        return "" if low <= value <= high else f"must be from {low} to {high}"
    if name == "timezone":
        try:
            ZoneInfo(value)
        except (KeyError, ValueError, OSError):
            return "is not a known time zone"
    if name == "club_contact" and value and not is_email(value):
        return "is not an email address"
    if name == "site_url":
        url = urlsplit(value)
        if (url.scheme not in ("http", "https") or not url.netloc or url.query
                or url.fragment or value.endswith("/") or value.split() != [value]):
            return "must be a web address such as https://club.example, with no final /"
    if name == "mail_sender":
        try:
            find_sender(value)
        except SettingsError:
            return "does not name a sender that can be loaded"
    return ""


class ConfigSource:
    """The settings in force. Call only while holding a transaction."""

    def __init__(self, path: Path) -> None:
        """Raises SettingsError if the file cannot be used."""
        self.path = path
        self._good = load(path)
        self.problem: str | None = None

    def current(self) -> Config:
        # A file seen to be good last time may just be caught halfway through a save.
        attempts = limits.FILE_READ_ATTEMPTS if self.problem is None else 1
        for attempt in range(1, attempts + 1):
            try:
                self._good = load(self.path)
                self.problem = None
                break
            except SettingsError as error:
                if attempt < attempts:
                    time.sleep(limits.FILE_READ_PAUSE_SECONDS)
                    continue
                if self.problem != str(error):
                    logging.error("keeping the previous settings: %s", error)
                self.problem = str(error)
        return self._good
