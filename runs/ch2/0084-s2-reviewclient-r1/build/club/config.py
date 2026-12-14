"""Club settings, kept in DATA_DIR/config.json and re-read whenever they are needed.

A file that cannot be read in full is never partly used and never replaced by defaults:
the server will not start with it, and refuses work if it breaks while running.
Settings left out of the file take their defaults.
"""

from __future__ import annotations

import json
import os
import tempfile
import zoneinfo
from dataclasses import asdict, dataclass, fields, replace

from . import validate
from .errors import ConfigError, Refused

# Whole-number settings and the range each must fall in.
RANGES = {
    "late_window_hours": (0, 24 * 60),
    "reminder_days": (0, 60),
    "reminder_hour": (0, 23),
    "max_guests": (0, 10),
    "login_link_days": (1, 365),
    "login_links_per_hour": (1, 1000),
    "session_days": (1, 3650),
    "mail_retry_hours": (0, 24 * 60),
}


@dataclass(frozen=True)
class Settings:
    timezone: str = "Europe/London"
    club_contact: str = ""          # reply address when a trip has no contacts
    late_window_hours: int = 24     # freed places are offered, not given, this close to a trip
    reminder_days: int = 2
    reminder_hour: int = 9          # club time
    max_guests: int = 1
    login_link_days: int = 7
    login_links_per_hour: int = 3
    session_days: int = 90
    mail_retry_hours: int = 48
    login_url: str = "https://club.example/login"

    @property
    def zone(self) -> zoneinfo.ZoneInfo:
        """The timezone, already known to be valid."""
        return zoneinfo.ZoneInfo(self.timezone)


def _whole(given: dict[str, object], key: str, default: int) -> int:
    value = given.get(key, default)
    low, high = RANGES[key]
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise ConfigError(f"config.json: {key} must be a whole number from {low} to {high}")
    return value


def _text(given: dict[str, object], key: str, default: str) -> str:
    value = given.get(key, default)
    if not isinstance(value, str):
        raise ConfigError(f"config.json: {key} must be text")
    return value.strip()


def parse_settings(given: object) -> Settings:
    """Check the decoded contents of config.json. Raises ConfigError for anything wrong."""
    if not isinstance(given, dict):
        raise ConfigError("config.json must hold a JSON object")
    unknown = sorted(set(given) - {f.name for f in fields(Settings)})
    if unknown:
        raise ConfigError(f"config.json: unknown setting {', '.join(map(repr, unknown))}")

    defaults = Settings()
    timezone = _text(given, "timezone", defaults.timezone)
    try:
        zoneinfo.ZoneInfo(timezone)
    except (ValueError, OSError, zoneinfo.ZoneInfoNotFoundError):
        raise ConfigError(f"config.json: unknown timezone {timezone!r}") from None

    club_contact = _text(given, "club_contact", defaults.club_contact)
    if club_contact:  # empty means the first organiser
        try:
            validate.email(club_contact)
        except Refused:
            raise ConfigError("config.json: club_contact must be an email address") from None

    login_url = _text(given, "login_url", defaults.login_url)
    if not validate.is_link_base(login_url):
        raise ConfigError("config.json: login_url must be an http(s) address without ? or #")

    return Settings(
        timezone=timezone,
        club_contact=club_contact,
        login_url=login_url,
        late_window_hours=_whole(given, "late_window_hours", defaults.late_window_hours),
        reminder_days=_whole(given, "reminder_days", defaults.reminder_days),
        reminder_hour=_whole(given, "reminder_hour", defaults.reminder_hour),
        max_guests=_whole(given, "max_guests", defaults.max_guests),
        login_link_days=_whole(given, "login_link_days", defaults.login_link_days),
        login_links_per_hour=_whole(given, "login_links_per_hour", defaults.login_links_per_hour),
        session_days=_whole(given, "session_days", defaults.session_days),
        mail_retry_hours=_whole(given, "mail_retry_hours", defaults.mail_retry_hours),
    )


class Config:
    def __init__(self, data_dir: str, default_contact: str) -> None:
        self.path = os.path.join(data_dir, "config.json")
        self.default_contact = default_contact

    def write_defaults_if_missing(self) -> None:
        """Leave a file on disk so the committee can see what there is to change.

        Written to a temporary file and moved into place, so it is never half there.
        Raises OSError if the folder cannot be written.
        """
        if os.path.exists(self.path):
            return
        handle, partial = tempfile.mkstemp(dir=os.path.dirname(self.path), suffix=".partial")
        try:
            with os.fdopen(handle, "w", encoding="utf-8") as f:
                json.dump(asdict(Settings(club_contact=self.default_contact)), f, indent=2)
            os.replace(partial, self.path)
        finally:
            if os.path.exists(partial):
                os.remove(partial)

    def load(self) -> Settings:
        """The settings now. A missing file means all defaults; a bad one raises ConfigError."""
        try:
            with open(self.path, encoding="utf-8-sig") as f:
                given = json.load(f)
        except FileNotFoundError:
            given = {}
        except OSError as error:
            raise ConfigError(f"config.json cannot be read: {error.strerror}") from None
        except json.JSONDecodeError as error:
            raise ConfigError(
                f"config.json is not valid JSON (line {error.lineno}, column {error.colno}:"
                f" {error.msg})") from None
        except (UnicodeDecodeError, RecursionError):
            raise ConfigError("config.json is not readable UTF-8 JSON") from None
        settings = parse_settings(given)
        return replace(settings, club_contact=settings.club_contact or self.default_contact)
