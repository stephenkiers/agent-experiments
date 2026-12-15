"""DATA_DIR/config.json: the club's numbers. Read once at start; every key is optional."""
import json
import logging
import os
from zoneinfo import ZoneInfo

log = logging.getLogger("club.config")


class ConfigError(Exception):
    pass


def _number(minimum, integer=False, maximum=None):
    def check(value):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError("must be a number")
        if integer and value != int(value):
            raise ValueError("must be a whole number")
        if value < minimum or (maximum is not None and value > maximum):
            raise ValueError("is out of range")
        return int(value) if integer else value
    return check


def _text(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("must be some text")
    return value.strip()


def _optional_text(value):
    return None if value is None or value == "" else _text(value)


def _zone(value):
    try:
        ZoneInfo(_text(value))
    except Exception:
        raise ValueError("is not a known time zone name")
    return value.strip()


# key: (default, validator). The defaults are the ones the client named.
SETTINGS = {
    "late_window_hours": (24, _number(0)),
    "reminder_days": (2, _number(0, integer=True)),
    "reminder_hour": (9, _number(0, integer=True, maximum=23)),
    "empty_place_alert_hours": (6, _number(0)),
    "timezone": ("Europe/London", _zone),
    "club_contact": (None, _optional_text),
    "login_link_base": ("https://club.example/login", _text),
    "login_link_days": (7, _number(0)),
    "session_days": (90, _number(0)),
    "login_links_per_hour": (3, _number(1, integer=True)),
    "mail_retry_minutes": (15, _number(1)),
    "mail_give_up_hours": (48, _number(0)),
}


class Config:
    def __init__(self, values):
        for key, value in values.items():
            setattr(self, key, value)
        self.zone = ZoneInfo(self.timezone)

    @classmethod
    def load(cls, data_dir):
        path = os.path.join(data_dir, "config.json")
        values = {key: default for key, (default, _) in SETTINGS.items()}
        if os.path.exists(path):
            try:
                with open(path, encoding="utf-8") as handle:
                    raw = json.load(handle)
            except (OSError, ValueError) as exc:
                raise ConfigError(f"Cannot read {path}: {exc}")
            if not isinstance(raw, dict):
                raise ConfigError(f"{path} must hold a JSON object.")
            for key, value in raw.items():
                if key not in SETTINGS:
                    log.warning("config.json: unknown setting %r ignored", key)
                    continue
                try:
                    values[key] = SETTINGS[key][1](value)
                except ValueError as exc:
                    raise ConfigError(f"config.json: {key} {exc} (got {value!r}).")
        else:
            with open(path, "w", encoding="utf-8") as handle:
                json.dump(values, handle, indent=2)
                handle.write("\n")
        return cls(values)
