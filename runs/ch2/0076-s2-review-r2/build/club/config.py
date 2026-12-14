"""Settings the club can change, read from DATA_DIR/config.json at start-up.

The file is optional, and so is every setting in it.
"""
import json
import os
from dataclasses import dataclass, fields
from zoneinfo import ZoneInfo

# Smallest and largest value of each number.
LIMITS = {
    "late_window_hours": (0, 720),
    "reminder_days": (0, 60),
    "reminder_hour": (0, 23),
    "dropout_notice_hours": (0, 720),
    "backups_kept": (1, 1000),
}


@dataclass(frozen=True)
class Config:
    timezone: str = "Europe/London"  # the club's local time, used in emails
    site_url: str = "https://club.example"
    late_window_hours: int = 24  # no automatic promotion this close to the start
    reminder_days: int = 2  # the reminder goes this many days before the trip...
    reminder_hour: int = 9  # ...at this hour, local time
    dropout_notice_hours: int = 48  # organisers hear about drop-outs this close
    backup_dir: str = ""  # empty means DATA_DIR/backups
    backups_kept: int = 14

    @property
    def zone(self):
        return ZoneInfo(self.timezone)


def load(data_dir):
    """Raises ValueError, with a message for the person running the server."""
    path = os.path.join(data_dir, "config.json")
    try:
        with open(path, encoding="utf-8") as file:
            values = json.load(file)
    except FileNotFoundError:
        values = {}
    except ValueError as error:
        raise ValueError(f"{path} is not valid JSON: {error}") from None
    if not isinstance(values, dict):
        raise ValueError(f"{path} must hold a JSON object")

    types = {field.name: type(field.default) for field in fields(Config)}
    for name, value in values.items():
        if name not in types:
            raise ValueError(f"{path}: there is no setting called '{name}'")
        if type(value) is not types[name]:
            raise ValueError(f"{path}: '{name}' has the wrong type")
        low, high = LIMITS.get(name, (None, None))
        if low is not None and not low <= value <= high:
            raise ValueError(f"{path}: '{name}' must be from {low} to {high}")

    if "site_url" in values:
        values["site_url"] = values["site_url"].rstrip("/")
    config = Config(**values)
    try:
        config.zone
    except (KeyError, ValueError, OSError):
        raise ValueError(f"{path}: unknown time zone '{config.timezone}'") from None
    return config
