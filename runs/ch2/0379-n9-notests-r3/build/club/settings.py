"""The committee's settings, kept in DATA_DIR/config.json and read at start-up."""

import json
import os
import zoneinfo
from dataclasses import asdict, dataclass, fields


class StartupError(Exception):
    """Something the person running the server has to fix before it can start."""


# The smallest and largest value each number may take.
LIMITS = {
    "late_window_hours": (0, 24 * 365),
    "reminder_days": (0, 365),
    "reminder_hour": (0, 23),
    "guest_limit": (0, 1),
    "login_link_days": (1, 3650),
    "session_days": (1, 3650),
    "login_links_per_hour": (1, 1000),
    "mail_retry_minutes": (1, 100000),
    "mail_retry_hours": (1, 100000),
}


@dataclass(frozen=True)
class Settings:
    timezone: str = "Europe/London"
    club_contact: str = ""
    late_window_hours: int = 24
    reminder_days: int = 2
    reminder_hour: int = 9
    guest_limit: int = 1
    login_link_days: int = 7
    session_days: int = 90
    login_links_per_hour: int = 3
    mail_retry_minutes: int = 5
    mail_retry_hours: int = 24
    signup_closes_hours: float = 0

    @property
    def zone(self):
        return zoneinfo.ZoneInfo(self.timezone)

    @classmethod
    def load(cls, data_dir):
        path = os.path.join(data_dir, "config.json")
        if not os.path.exists(path):
            with open(path, "w", encoding="utf-8") as file:
                json.dump(asdict(cls()), file, indent=2)
                file.write("\n")
        try:
            with open(path, encoding="utf-8-sig") as file:
                values = json.load(file)
        except ValueError as problem:
            raise StartupError(f"{path} is not valid JSON: {problem}")
        if not isinstance(values, dict):
            raise StartupError(f"{path} must hold a JSON object.")
        unknown = set(values) - {field.name for field in fields(cls)}
        if unknown:
            raise StartupError(f"{path} has unknown settings: {', '.join(sorted(unknown))}")
        for name, (low, high) in LIMITS.items():
            if name in values and not (type(values[name]) is int and low <= values[name] <= high):
                raise StartupError(f"{path}: {name} must be a whole number from {low} to {high}.")
        closes = values.get("signup_closes_hours", 0)
        # type() keeps out true and false; the range keeps out NaN and Infinity.
        if not (type(closes) in (int, float) and 0 <= closes < float("inf")):
            raise StartupError(f"{path}: signup_closes_hours must be a number, 0 or more.")
        for name in ("timezone", "club_contact"):
            if name in values and not isinstance(values[name], str):
                raise StartupError(f"{path}: {name} must be text.")
        settings = cls(**values)
        try:
            settings.zone
        except (zoneinfo.ZoneInfoNotFoundError, ValueError, OSError):
            raise StartupError(f"{path}: unknown timezone {settings.timezone!r}.")
        return settings
