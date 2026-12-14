"""The club's adjustable settings, kept in DATA_DIR/config.json.

The file is read every time it is needed, so changes apply without a restart. A
setting that is left out has its default. Anything wrong with the file is an
error: the server won't start, or refuses requests until it is put right.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import asdict, dataclass, fields, replace
from typing import Any, Dict, Tuple
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from . import limits, validate
from .errors import ConfigError


@dataclass(frozen=True)
class Config:
    """Settings already checked; build from a file with `ConfigFile.load`."""

    timezone: str = "Europe/London"
    club_contact: str = ""  # empty means ORGANISER_EMAIL
    site_url: str = "https://club.example"
    late_window_hours: int = 24
    empty_place_alert_hours: int = 6
    reminder_days: int = 2
    reminder_hour: int = 9
    guests_per_member: int = 1  # 0 or 1
    login_link_days: int = 7
    login_links_per_hour: int = 3
    session_days: int = 90
    mail_retry_hours: int = 48

    @property
    def zone(self) -> ZoneInfo:
        """The club's time zone. The name was checked when read."""
        return ZoneInfo(self.timezone)

    def link(self, path: str) -> str:
        """A web address for the screens."""
        return f"{self.site_url.rstrip('/')}/{path}"


_HOURS_IN_A_YEAR = 24 * 365

# Allowed range for each number.
RANGES: Dict[str, Tuple[int, int]] = {
    "late_window_hours": (0, _HOURS_IN_A_YEAR),
    "empty_place_alert_hours": (0, _HOURS_IN_A_YEAR),
    "reminder_days": (0, 365),
    "reminder_hour": (0, 23),
    "guests_per_member": (0, 1),
    "login_link_days": (1, 365),
    "login_links_per_hour": (1, 1000),
    "session_days": (1, 3650),
    "mail_retry_hours": (0, _HOURS_IN_A_YEAR),
}

_URL = re.compile(r"https?://[^\s/?#]+(/[^\s?#]*)?")


def _number(key: str, value: object) -> int:
    low, high = RANGES[key]
    if type(value) is not int or not low <= value <= high:
        raise ConfigError(f"config.json: {key} must be a whole number from {low} to {high}")
    return value


def _string(key: str, value: object) -> str:
    if not isinstance(value, str):
        raise ConfigError(f"config.json: {key} must be text in quotes")
    value = value.strip()
    if key == "timezone":
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError, OSError):
            raise ConfigError(f"config.json: unknown timezone {value!r}") from None
    elif key == "site_url" and (len(value) > limits.MAX_URL or not _URL.fullmatch(value)):
        raise ConfigError("config.json: site_url must be a web address like https://club.example")
    elif key == "club_contact" and value and not validate.is_email(value):
        raise ConfigError("config.json: club_contact must be an email address")
    return value


def parse(text: str) -> Config:
    """Raises ConfigError naming the first thing wrong."""
    try:
        stored = json.loads(text)
    except (ValueError, RecursionError) as problem:
        raise ConfigError(f"config.json is not valid JSON: {problem}") from None
    if not isinstance(stored, dict):
        raise ConfigError("config.json must hold a JSON object, in { }")
    known = {field.name for field in fields(Config)}
    values: Dict[str, Any] = {}
    for key, value in stored.items():
        if key not in known:
            raise ConfigError(f"config.json: there is no setting called {key!r}")
        values[key] = _number(key, value) if key in RANGES else _string(key, value)
    return Config(**values)


class ConfigFile:
    """DATA_DIR/config.json."""

    def __init__(self, data_dir: str, organiser_email: str) -> None:
        self.path = os.path.join(data_dir, "config.json")
        self.organiser_email = organiser_email

    def create_if_missing(self) -> None:
        """Write the defaults on first start. Raises ConfigError if it can't."""
        values = asdict(Config(club_contact=self.organiser_email))
        try:
            with open(self.path, "x", encoding="utf-8") as handle:
                json.dump(values, handle, indent=2)
                handle.write("\n")
        except FileExistsError:
            return
        except OSError as problem:
            raise ConfigError(f"config.json cannot be written: {problem}") from None

    def load(self) -> Config:
        """Raises ConfigError if the file is missing, unreadable or wrong."""
        try:
            with open(self.path, "rb") as handle:
                raw = handle.read(limits.MAX_CONFIG + 1)
            if len(raw) > limits.MAX_CONFIG:
                raise ConfigError("config.json is too large")
            config = parse(raw.decode("utf-8-sig"))
        except (OSError, UnicodeDecodeError) as problem:
            raise ConfigError(f"config.json cannot be read: {problem}") from None
        if config.club_contact:
            return config
        return replace(config, club_contact=self.organiser_email)
