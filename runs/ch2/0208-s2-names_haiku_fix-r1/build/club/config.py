"""The club's settings, from DATA_DIR/config.json.

The file is checked when the service starts; a mistake stops the start with a
message saying what is wrong. Once running, edits are picked up without a
restart. A broken edit is logged and the last good settings stay in use.
"""

import json
import logging

from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .people import is_valid_email, normalise_email

log = logging.getLogger("club")

DEFAULTS = {
    "late_window_hours": 24,  # in this many hours before a trip, freed places go to whoever accepts first
    "claim_hours": 24,  # how long someone offered a place has to take it
    "reminder_days": 2,  # the reminder goes out this many days before the trip...
    "reminder_hour": 9,  # ...at this hour (0-23) in club time
    "timezone": "Europe/London",  # the club's timezone, for everything shown or sent
    "club_contact": "",  # a shared address for mail not about one trip; "" for none
    "login_link_days": 7,  # how long an emailed login link works
    "session_days": 90,  # how long someone stays logged in
    "login_links_per_hour": 3,  # most login links sent to one address in an hour
    "mail_retry_hours": 24,  # how long a failed email is retried
    "site_url": "https://club.example",  # where the links in emails point
}

WHOLE_NUMBERS = {
    "late_window_hours": (0, None),
    "claim_hours": (1, None),
    "reminder_days": (0, None),
    "reminder_hour": (0, 23),
    "login_link_days": (1, None),
    "session_days": (1, None),
    "login_links_per_hour": (1, None),
    "mail_retry_hours": (1, None),
}


class ConfigError(Exception):
    """config.json has a mistake. The message says what."""


def check_config(raw):
    """Check the settings read from config.json and return the full settings, with defaults filled in."""
    if not isinstance(raw, dict):
        raise ConfigError("config.json must hold one JSON object of settings, such as {\"claim_hours\": 24}.")
    unknown = [key for key in raw if key not in DEFAULTS]
    if unknown:
        raise ConfigError(
            f"config.json has an unknown setting '{unknown[0]}'. "
            f"The settings are: {', '.join(DEFAULTS)}."
        )
    settings = {**DEFAULTS, **raw}

    for key, (low, high) in WHOLE_NUMBERS.items():
        value = settings[key]
        if type(value) is not int:
            raise ConfigError(f"'{key}' must be a whole number, such as {DEFAULTS[key]}; it is {value!r}.")
        if value < low or (high is not None and value > high):
            limit = f"between {low} and {high}" if high is not None else f"at least {low}"
            raise ConfigError(f"'{key}' must be {limit}; it is {value}.")

    zone = settings["timezone"]
    try:
        if not isinstance(zone, str):
            raise ValueError
        ZoneInfo(zone)
    except (ValueError, ZoneInfoNotFoundError):
        raise ConfigError(
            f"'timezone' must be an IANA time zone name such as Europe/London; it is {zone!r}."
        ) from None

    contact = settings["club_contact"]
    if not isinstance(contact, str):
        raise ConfigError("'club_contact' must be one email address, or \"\" for none.")
    contact = normalise_email(contact) if contact.strip() else ""
    if contact and not is_valid_email(contact):
        raise ConfigError("'club_contact' must be one email address, or \"\" for none.")
    settings["club_contact"] = contact

    site = settings["site_url"]
    if not isinstance(site, str) or not site.startswith(("https://", "http://")):
        raise ConfigError("'site_url' must start with https://, the address the links in emails point to.")
    settings["site_url"] = site.rstrip("/")
    return settings


class Config:
    """Reads config.json, keeping the last good settings."""

    def __init__(self, path):
        self.path = path
        self._stamp = None
        self._settings = None

    def ensure_file(self):
        """Write config.json with the defaults, if there isn't one yet."""
        if not self.path.exists():
            self.path.write_text(json.dumps(DEFAULTS, indent=2) + "\n", encoding="utf-8")

    def load(self):
        """Read and check config.json now. Raises ConfigError if it has a mistake."""
        try:
            text = self.path.read_text(encoding="utf-8")
        except OSError as exc:
            raise ConfigError(f"config.json can't be read: {exc}") from exc
        try:
            raw = json.loads(text)
        except json.JSONDecodeError as exc:
            raise ConfigError(f"config.json isn't valid JSON: {exc}") from exc
        settings = check_config(raw)
        self._stamp = self._file_stamp()
        self._settings = settings
        return settings

    def current(self):
        """The settings to use right now."""
        stamp = self._file_stamp()
        if stamp is None:
            return check_config({})
        if stamp == self._stamp and self._settings is not None:
            return self._settings
        try:
            return self.load()
        except ConfigError as exc:
            log.error("%s The previous settings stay in use until it is fixed.", exc)
            self._stamp = stamp
            return self._settings if self._settings is not None else check_config({})

    def _file_stamp(self):
        try:
            info = self.path.stat()
        except OSError:
            return None
        return (info.st_mtime_ns, info.st_size)
