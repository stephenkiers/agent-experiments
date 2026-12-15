"""Club settings, read from DATA_DIR/config.json.

The file is created with the defaults if it is missing. Settings are read once at
startup, so a change takes effect after a restart.
"""

import json
import os
from dataclasses import asdict, dataclass
from zoneinfo import ZoneInfo

from .emails import is_email
from .errors import StartupError
from .store import write_json_file

CONFIG_FILE = "config.json"

# Whole-number settings: name -> (smallest allowed, largest allowed or None).
WHOLE_NUMBERS = {
    "late_window_hours": (0, None),
    "reminder_days": (0, None),
    "reminder_hour": (0, 23),
    "guest_limit": (0, 1),
    "login_link_days": (1, None),
    "session_days": (1, None),
    "login_links_per_hour": (1, None),
    "mail_retry_minutes": (1, None),
    "mail_retry_hours": (1, None),
}


@dataclass(frozen=True)
class Config:
    timezone: str = "Europe/London"        # club time: used for every time shown or sent
    late_window_hours: int = 24            # in this window before a trip, freed places are offered, not given
    reminder_days: int = 2                 # reminders go out this many days before the trip ...
    reminder_hour: int = 9                 # ... at this hour (club time)
    guest_limit: int = 1                   # guests per member per trip: 0 or 1
    login_link_days: int = 7               # how long an emailed login link works
    session_days: int = 90                 # how long a login lasts
    login_links_per_hour: int = 3          # login links per email address per hour
    mail_retry_minutes: int = 5            # gap between retries of a failed mail
    mail_retry_hours: int = 24             # retries stop this long after the first failure
    club_contact: "str | None" = None      # used for replies when a trip has no organisers left
    site_url: str = "https://club.example"  # where login links point


def load_config(data_dir):
    path = os.path.join(data_dir, CONFIG_FILE)
    defaults = asdict(Config())
    if not os.path.exists(path):
        write_json_file(path, defaults)
        return Config()
    try:
        with open(path, encoding="utf-8") as handle:
            raw = json.load(handle)
    except json.JSONDecodeError as error:
        raise StartupError(f"{path} is not valid JSON ({error}). Correct it, or delete it to get the defaults.")
    except OSError as error:
        raise StartupError(f"{path} cannot be read ({error}).")
    if not isinstance(raw, dict):
        raise StartupError(f"{path} must hold a JSON object of settings.")
    unknown = sorted(set(raw) - set(defaults))
    if unknown:
        raise StartupError(f"{path} has settings the server does not know: {', '.join(unknown)}. Check the spelling.")
    return _validate({**defaults, **raw}, path)


def _validate(values, path):
    def problem(name, text):
        return StartupError(f"{path}: '{name}' {text}.")

    for name, (smallest, largest) in WHOLE_NUMBERS.items():
        value = values[name]
        if isinstance(value, bool) or not isinstance(value, int):
            raise problem(name, f"must be a whole number, not {value!r}")
        if largest is None and value < smallest:
            raise problem(name, f"must be {smallest} or more (got {value})")
        if largest is not None and not smallest <= value <= largest:
            raise problem(name, f"must be from {smallest} to {largest} (got {value})")

    zone = values["timezone"]
    if not isinstance(zone, str):
        raise problem("timezone", "must be a time zone name such as Europe/London")
    try:
        ZoneInfo(zone)
    except (ValueError, KeyError, OSError):
        raise problem("timezone", f"is not a time zone this system knows (got {zone!r}); try Europe/London")

    club_contact = values["club_contact"]
    if club_contact == "":
        club_contact = None
    if club_contact is not None and not is_email(club_contact):
        raise problem("club_contact", "must be an email address, or null to use the first organiser's")

    site_url = values["site_url"]
    if not isinstance(site_url, str) or not site_url.startswith(("http://", "https://")):
        raise problem("site_url", "must start with http:// or https://")

    return Config(**{**values, "club_contact": club_contact, "site_url": site_url.rstrip("/")})
