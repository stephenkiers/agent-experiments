"""Settings from DATA_DIR/config.json, read once at start-up. Every key is optional."""

import json
from dataclasses import dataclass
from zoneinfo import ZoneInfo


class ConfigError(Exception):
    pass


@dataclass(frozen=True)
class Config:
    timezone: ZoneInfo
    reminder_days: int
    reminder_hour: int
    late_window_hours: float
    club_name: str
    club_contact: tuple  # email addresses; empty means "the organisers"


def load_config(data_dir):
    path = data_dir / "config.json"
    try:
        raw = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    except (OSError, ValueError) as error:
        raise ConfigError(str(error)) from error
    if not isinstance(raw, dict):
        raise ConfigError("it must hold a JSON object")

    def number(key, default, low, high, kinds=(int,)):
        value = raw.get(key, default)
        if isinstance(value, bool) or not isinstance(value, kinds) or not low <= value <= high:
            raise ConfigError(f"{key} must be a number from {low} to {high}")
        return value

    try:
        timezone = ZoneInfo(raw.get("timezone", "Europe/London"))
    except (KeyError, ValueError, TypeError) as error:
        raise ConfigError("timezone must be an IANA name such as Europe/London") from error

    contact = raw.get("club_contact") or []
    if isinstance(contact, str):
        contact = [contact]
    if not isinstance(contact, list) or not all(isinstance(c, str) and "@" in c for c in contact):
        raise ConfigError("club_contact must be an email address or a list of them")

    return Config(
        timezone=timezone,
        reminder_days=number("reminder_days", 2, 0, 365),
        reminder_hour=number("reminder_hour", 9, 0, 23),
        late_window_hours=number("late_window_hours", 24, 0, 24 * 365, (int, float)),
        club_name=str(raw.get("club_name", "Walking Club")),
        club_contact=tuple(contact),
    )
