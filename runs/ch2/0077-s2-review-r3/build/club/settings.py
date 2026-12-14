"""The club's own settings, from DATA_DIR/config.json.

Every setting has a default and the file is optional. It is read again whenever
it is needed, so edits take effect without a restart. A broken edit is ignored
(the last good settings stay in use) and reported by the health check.
"""
import json
import logging
import os
import string
from dataclasses import dataclass, field
from zoneinfo import ZoneInfo

from . import mail

FILE_NAME = "config.json"


@dataclass(frozen=True)
class Settings:
    timezone: str = "Europe/London"
    late_window_hours: int = 24
    reminder_days: int = 2
    reminder_hour: int = 9
    login_url: str = "https://club.example/login"
    trip_url: str = ""  # e.g. "https://club.example/trips/{id}"
    club_name: str = "The walking club"
    club_contact: str = ""
    wording: dict = field(default_factory=dict)
    backup_dir: str = "backups"  # relative paths are inside DATA_DIR
    backups_kept: int = 30

    @property
    def zone(self):
        return ZoneInfo(self.timezone)


_RANGES = {
    "late_window_hours": (0, 24 * 14),
    "reminder_days": (0, 60),
    "reminder_hour": (0, 23),
    "backups_kept": (1, 3650),
}


def _check_wording(wording):
    for key, parts in wording.items():
        if key not in mail.TEMPLATES:
            raise ValueError(f"wording: there is no email called '{key}'")
        if not isinstance(parts, dict) or set(parts) - {"subject", "text"}:
            raise ValueError(f"wording: '{key}' may only have 'subject' and 'text'")
        for part, template in parts.items():
            if not isinstance(template, str) or (part == "subject" and not template.isprintable()):
                raise ValueError(f"wording: '{key}' {part} must be text")
            for _, name, spec, conversion in string.Formatter().parse(template):
                if name is not None and (name not in mail.PLACEHOLDERS or spec or conversion):
                    allowed = ", ".join("{%s}" % p for p in mail.PLACEHOLDERS)
                    raise ValueError(f"wording: '{key}' can only use {allowed}")


def parse(values):
    """Settings from the decoded file, or ValueError saying what is wrong."""
    if not isinstance(values, dict):
        raise ValueError("the file must hold a JSON object")
    defaults = Settings()
    for name, value in values.items():
        if name not in Settings.__dataclass_fields__:
            raise ValueError(f"unknown setting '{name}'")
        if type(value) is not type(getattr(defaults, name)):
            raise ValueError(f"'{name}' has the wrong type")
        if name in _RANGES:
            low, high = _RANGES[name]
            if not low <= value <= high:
                raise ValueError(f"'{name}' must be from {low} to {high}")
    settings = Settings(**values)
    try:
        ZoneInfo(settings.timezone)
    except Exception:
        raise ValueError(f"unknown timezone '{settings.timezone}'") from None
    _check_wording(settings.wording)
    return settings


class Config:
    def __init__(self, data_dir):
        self._path = os.path.join(data_dir, FILE_NAME)
        self._last_good = None
        self.problem = None

    def get(self):
        try:
            try:
                with open(self._path, encoding="utf-8-sig") as file:
                    settings = parse(json.load(file))
            except FileNotFoundError:
                settings = Settings()
        except (OSError, ValueError) as error:
            if self._last_good is None:
                raise ValueError(f"{self._path}: {error}") from None
            if self.problem is None:
                logging.error("Ignoring %s: %s", self._path, error)
            self.problem = f"config.json is being ignored: {error}"
            return self._last_good
        self._last_good, self.problem = settings, None
        return settings
