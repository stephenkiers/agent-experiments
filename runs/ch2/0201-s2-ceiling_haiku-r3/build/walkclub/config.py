"""The club's settings, read from `DATA_DIR/config.json` when the server starts.

Every key is optional. A value that is wrong stops the server with a plain message;
nothing falls back silently. Unknown keys are reported as a warning and ignored.
"""

import json
import os
from dataclasses import dataclass
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .errors import StartupError

FILE_NAME = "config.json"


@dataclass(frozen=True)
class Config:
    club_name: str = "The Walking Club"
    timezone: str = "Europe/London"
    reminder_days: int = 2
    reminder_hour: int = 9
    late_window_hours: int = 24
    guest_limit: int = 1
    empty_place_alert_hours: int = 6
    claim_hours: int = 24
    club_contact: str | None = None
    public_url: str = "https://club.example"

    @property
    def zone(self):
        return ZoneInfo(self.timezone)


def _check_int(name, value, minimum, maximum=None):
    if isinstance(value, bool) or not isinstance(value, int):
        raise StartupError(f"The setting {name} in config.json must be a whole number.")
    if value < minimum or (maximum is not None and value > maximum):
        bound = f"between {minimum} and {maximum}" if maximum is not None else f"at least {minimum}"
        raise StartupError(f"The setting {name} in config.json must be {bound}.")
    return value


def _check_text(name, value):
    if not isinstance(value, str) or not value.strip():
        raise StartupError(f"The setting {name} in config.json must be some text.")
    return value.strip()


def load_config(data_dir):
    """Return (Config, warnings). Raises StartupError for a bad file or value."""
    path = os.path.join(data_dir, FILE_NAME)
    if not os.path.exists(path):
        return Config(), []
    try:
        with open(path, encoding="utf-8") as handle:
            raw = json.load(handle)
    except json.JSONDecodeError as error:
        raise StartupError(
            f"config.json is not valid JSON (line {error.lineno}), so the server will not start."
        ) from error
    if not isinstance(raw, dict):
        raise StartupError("config.json must hold a single JSON object, so the server will not start.")

    values = {}
    if "club_name" in raw:
        values["club_name"] = _check_text("club_name", raw["club_name"])
    if "timezone" in raw:
        name = _check_text("timezone", raw["timezone"])
        try:
            ZoneInfo(name)
        except (ZoneInfoNotFoundError, ValueError) as error:
            raise StartupError(
                f"The time zone {name!r} in config.json is not known. "
                "Use an IANA name such as Europe/London."
            ) from error
        values["timezone"] = name
    if "reminder_days" in raw:
        values["reminder_days"] = _check_int("reminder_days", raw["reminder_days"], 0)
    if "reminder_hour" in raw:
        values["reminder_hour"] = _check_int("reminder_hour", raw["reminder_hour"], 0, 23)
    if "late_window_hours" in raw:
        values["late_window_hours"] = _check_int("late_window_hours", raw["late_window_hours"], 0)
    if "guest_limit" in raw:
        values["guest_limit"] = _check_int("guest_limit", raw["guest_limit"], 0)
    if "empty_place_alert_hours" in raw:
        values["empty_place_alert_hours"] = _check_int(
            "empty_place_alert_hours", raw["empty_place_alert_hours"], 0
        )
    if "claim_hours" in raw:
        values["claim_hours"] = _check_int("claim_hours", raw["claim_hours"], 1)
    if "club_contact" in raw and raw["club_contact"] is not None:
        contact = _check_text("club_contact", raw["club_contact"])
        if "@" not in contact:
            raise StartupError("The setting club_contact in config.json must be an email address.")
        values["club_contact"] = contact
    if "public_url" in raw:
        values["public_url"] = _check_text("public_url", raw["public_url"]).rstrip("/")

    known = set(Config.__dataclass_fields__)
    warnings = [f"config.json: unknown setting {key!r} is ignored." for key in raw if key not in known]
    return Config(**values), warnings
