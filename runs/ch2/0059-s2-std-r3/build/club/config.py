"""Settings, read and checked once at start-up."""

import json
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from club import validation
from club.errors import Refused

CONFIG_FILE = "config.json"
_MAX_CONFIG_BYTES = 10_000
_KEYS = frozenset(
    {
        "timezone",
        "late_window_hours",
        "reminder_days",
        "reminder_hour",
        "empty_place_alert_hours",
        "club_contact",
    }
)


class ConfigError(Exception):
    """A setting is missing or wrong; the server must not start."""


@dataclass(frozen=True)
class ClubConfig:
    timezone: ZoneInfo
    late_window_hours: int
    reminder_days: int
    reminder_hour: int
    empty_place_alert_hours: int
    club_contact: str


@dataclass(frozen=True)
class Settings:
    port: int
    data_dir: Path
    organiser_email: str
    club: ClubConfig


def load_settings(environ: Mapping[str, str]) -> Settings:
    """Read PORT, DATA_DIR, ORGANISER_EMAIL and the optional DATA_DIR/config.json.

    Creates DATA_DIR if needed. Raises ConfigError if any value is missing or wrong,
    or the folder or file cannot be used.
    """
    port = _required(environ, "PORT")
    if not (port.isascii() and port.isdigit() and len(port) <= 5 and 1 <= int(port) <= 65535):
        raise ConfigError("PORT must be a number from 1 to 65535")
    data_dir = Path(_required(environ, "DATA_DIR"))
    try:
        organiser = validation.email(_required(environ, "ORGANISER_EMAIL"), "ORGANISER_EMAIL")
        data_dir.mkdir(parents=True, exist_ok=True)
        club = load_club_config(data_dir / CONFIG_FILE, default_contact=organiser)
    except Refused as error:
        raise ConfigError(error.message) from error
    except OSError as error:
        raise ConfigError(f"cannot use DATA_DIR: {error}") from error
    return Settings(int(port), data_dir, organiser, club)


def load_club_config(path: Path, default_contact: str) -> ClubConfig:
    """Read the club's settings, using defaults for anything not given.

    Raises ConfigError for a file that is too big, not a JSON object, or holds an unknown
    or wrong field; OSError if an existing file cannot be read.
    """
    given = _read_object(path) if path.exists() else {}
    unknown = sorted(set(given) - _KEYS)
    if unknown:
        raise ConfigError(f"unknown settings in {path.name}: {', '.join(unknown)}")
    try:
        return ClubConfig(
            timezone=_zone(given.get("timezone", "Europe/London")),
            late_window_hours=validation.integer(
                given.get("late_window_hours", 24), "late_window_hours", 0, 168
            ),
            reminder_days=validation.integer(given.get("reminder_days", 2), "reminder_days", 0, 60),
            reminder_hour=validation.integer(given.get("reminder_hour", 9), "reminder_hour", 0, 23),
            empty_place_alert_hours=validation.integer(
                given.get("empty_place_alert_hours", 6), "empty_place_alert_hours", 0, 168
            ),
            club_contact=validation.email(
                given.get("club_contact", default_contact), "club_contact"
            ),
        )
    except Refused as error:
        raise ConfigError(f"{path.name}: {error.message}") from error


def _required(environ: Mapping[str, str], name: str) -> str:
    value = environ.get(name, "")
    if not value or len(value) > 1000:
        raise ConfigError(f"the environment variable {name} must be set")
    return value


def _read_object(path: Path) -> dict[str, object]:
    with path.open("rb") as handle:
        raw = handle.read(_MAX_CONFIG_BYTES + 1)
    if len(raw) > _MAX_CONFIG_BYTES:
        raise ConfigError(f"{path.name} is too big")
    try:
        data: object = json.loads(raw)
    except ValueError as error:
        raise ConfigError(f"{path.name} is not valid JSON") from error
    if not isinstance(data, dict):
        raise ConfigError(f"{path.name} must hold a JSON object")
    return {str(key): value for key, value in data.items()}


def _zone(value: object) -> ZoneInfo:
    name = validation.text(value, "timezone", 64)
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError) as error:
        raise ConfigError(f"timezone {name!r} is not known") from error
