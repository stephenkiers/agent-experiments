"""Settings from the environment and the club's config file, all checked at startup."""

import json
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from walking import validate
from walking.domain import Refused

_LARGEST_CONFIG_BYTES = 10_000


class ConfigError(Exception):
    """The server cannot start with these settings."""


@dataclass(frozen=True)
class Config:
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
    config: Config


def load_config(path: Path, default_contact: str) -> Config:
    """Read the config file. A missing file or field takes its default.

    Raises ConfigError if the file cannot be read, is too large, is not a JSON
    object, names an unknown field or holds a bad value.
    """
    raw: object = {}
    try:
        if path.exists():
            if path.stat().st_size > _LARGEST_CONFIG_BYTES:
                raise ConfigError(f"{path} is too large")
            raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise ConfigError(f"cannot read {path}: {error}") from error
    if not isinstance(raw, dict):
        raise ConfigError(f"{path} must hold a JSON object")
    values: dict[str, object] = {
        "timezone": "Europe/London",
        "late_window_hours": 24,
        "reminder_days": 2,
        "reminder_hour": 9,
        "empty_place_alert_hours": 6,
        "club_contact": default_contact,
    }
    unknown = set(raw) - set(values)
    if unknown:
        raise ConfigError(f"{path} has unknown fields: {sorted(unknown)}")
    values.update(raw)
    try:
        return Config(
            timezone=ZoneInfo(validate.text(values["timezone"], "timezone", 64)),
            late_window_hours=validate.whole_number(
                values["late_window_hours"], "late_window_hours", 0, 720
            ),
            reminder_days=validate.whole_number(values["reminder_days"], "reminder_days", 0, 60),
            reminder_hour=validate.whole_number(values["reminder_hour"], "reminder_hour", 0, 23),
            empty_place_alert_hours=validate.whole_number(
                values["empty_place_alert_hours"], "empty_place_alert_hours", 0, 720
            ),
            club_contact=validate.email(values["club_contact"], "club_contact"),
        )
    except Refused as error:
        raise ConfigError(f"{path}: {error.message}") from error
    except (ZoneInfoNotFoundError, ValueError) as error:
        raise ConfigError(f"{path}: timezone is not a known time zone") from error


def load_settings(environ: Mapping[str, str], default_config: Path) -> Settings:
    """Check PORT, DATA_DIR, ORGANISER_EMAIL, CONFIG_FILE and the config file.

    Raises ConfigError naming the first setting that is missing or bad.
    """
    missing = [name for name in ("PORT", "DATA_DIR", "ORGANISER_EMAIL") if not environ.get(name)]
    if missing:
        raise ConfigError(f"environment variables not set: {', '.join(missing)}")
    port = environ["PORT"]
    if not (port.isascii() and port.isdigit() and len(port) <= 5 and 1 <= int(port) <= 65535):
        raise ConfigError("PORT must be a number from 1 to 65535")
    data_dir = environ["DATA_DIR"]
    if len(data_dir) > 1000:
        raise ConfigError("DATA_DIR is too long")
    try:
        organiser = validate.email(environ["ORGANISER_EMAIL"], "ORGANISER_EMAIL")
    except Refused as error:
        raise ConfigError(error.message) from error
    config_file = environ.get("CONFIG_FILE")
    if config_file and not Path(config_file).is_file():
        raise ConfigError("CONFIG_FILE does not name a file")
    config = load_config(Path(config_file) if config_file else default_config, organiser)
    return Settings(int(port), Path(data_dir), organiser, config)
