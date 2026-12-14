"""Settings from the environment and the optional ``DATA_DIR/config.json``."""

import json
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from club import validation
from club.errors import ConfigError, Invalid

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


@dataclass(frozen=True)
class Config:
    port: int
    data_dir: Path
    organiser_email: str
    timezone: ZoneInfo
    late_window_hours: int
    reminder_days: int
    reminder_hour: int
    empty_place_alert_hours: int
    club_contact: str


def load(environment: Mapping[str, str]) -> Config:
    """Read and validate every setting.

    PORT, DATA_DIR and ORGANISER_EMAIL must be set. DATA_DIR need not exist.
    Raises ConfigError for a missing or bad value, an unknown config key, or a
    config file that cannot be read.
    """
    try:
        port_text = _required(environment, "PORT")
        if not (port_text.isascii() and port_text.isdigit() and len(port_text) <= 5):
            raise ConfigError("PORT must be a number")
        port = validation.whole_number(int(port_text), "PORT", 1, 65535)
        data_dir = Path(_required(environment, "DATA_DIR"))
        organiser = validation.email(_required(environment, "ORGANISER_EMAIL"), "ORGANISER_EMAIL")
        settings = _read_file(data_dir / "config.json")
        zone = validation.text(settings.get("timezone", "Europe/London"), "timezone", 64)
        return Config(
            port=port,
            data_dir=data_dir,
            organiser_email=organiser,
            timezone=ZoneInfo(zone),
            late_window_hours=_number(settings, "late_window_hours", 24, 336),
            reminder_days=_number(settings, "reminder_days", 2, 60),
            reminder_hour=_number(settings, "reminder_hour", 9, 23),
            empty_place_alert_hours=_number(settings, "empty_place_alert_hours", 6, 336),
            club_contact=validation.email(settings.get("club_contact", organiser), "club_contact"),
        )
    except Invalid as error:
        raise ConfigError(error.message) from error
    except (ZoneInfoNotFoundError, ValueError) as error:
        raise ConfigError("timezone is not a known time zone") from error


def _required(environment: Mapping[str, str], name: str) -> str:
    value = environment.get(name, "")
    if not value or len(value) > 1000:
        raise ConfigError(f"{name} must be set, and at most 1000 characters")
    return value


def _number(settings: Mapping[str, object], key: str, default: int, highest: int) -> int:
    return validation.whole_number(settings.get(key, default), key, 0, highest)


def _read_file(path: Path) -> dict[str, object]:
    try:
        with path.open("rb") as file:
            raw = file.read(_MAX_CONFIG_BYTES + 1)
    except FileNotFoundError:
        return {}  # The file is optional: every setting has a default.
    except OSError as error:
        raise ConfigError("config.json cannot be read") from error
    if len(raw) > _MAX_CONFIG_BYTES:
        raise ConfigError("config.json is too large")
    try:
        content: object = json.loads(raw)
    except (ValueError, RecursionError) as error:
        raise ConfigError("config.json is not valid JSON") from error
    if not isinstance(content, dict):
        raise ConfigError("config.json must hold a JSON object")
    settings: dict[str, object] = {str(key): value for key, value in content.items()}
    unknown = sorted(settings.keys() - _KEYS)
    if unknown:
        raise ConfigError(f"config.json has unknown settings: {', '.join(unknown)}")
    return settings
