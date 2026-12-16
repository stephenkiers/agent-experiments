"""Settings from the environment and DATA_DIR/config.json, read once at start."""
import json
import logging
import os
from dataclasses import dataclass
from zoneinfo import ZoneInfo

from .validate import normalise_email

# name: (default, lowest, highest)
NUMBERS = {
    "late_window_hours": (24, 0, 24 * 365),
    "reminder_days": (2, 1, 365),
    "reminder_hour": (9, 0, 23),
    "guest_limit": (1, 0, 1),
    "login_link_days": (7, 1, 3650),
    "session_days": (90, 1, 3650),
    "login_links_per_hour": (3, 1, 1000),
    "mail_retry_hours": (24, 0, 24 * 365),
}
DEFAULT_TIMEZONE = "Europe/London"


class BadSetting(Exception):
    """A setting the server must not start with."""


@dataclass(frozen=True)
class Settings:
    data_dir: str
    port: int
    organiser_email: str
    auth: str
    mail_sender: str
    import_file: str
    timezone: ZoneInfo
    club_contact: str
    late_window_hours: int
    reminder_days: int
    reminder_hour: int
    guest_limit: int
    login_link_days: int
    session_days: int
    login_links_per_hour: int
    mail_retry_hours: int


def load(environ):
    data_dir = environ.get("DATA_DIR")
    if not data_dir:
        raise BadSetting("DATA_DIR is not set")
    try:
        port = int(environ.get("PORT", ""))
        if not 0 <= port <= 65535:
            raise ValueError
    except ValueError:
        raise BadSetting("PORT must be a port number") from None

    auth = environ.get("AUTH") or "link"
    if auth not in ("link", "header"):
        raise BadSetting("AUTH must be 'link' or 'header'")

    organiser = environ.get("ORGANISER_EMAIL", "")
    if organiser:
        organiser = normalise_email(organiser)
        if organiser is None:
            raise BadSetting("ORGANISER_EMAIL is not an email address")

    config = _read_config(data_dir)
    values = {}
    for name, (default, lowest, highest) in NUMBERS.items():
        value = config.pop(name, default)
        if type(value) is not int or not lowest <= value <= highest:
            raise BadSetting(
                f"{name} in config.json must be a whole number from {lowest} to {highest}")
        values[name] = value

    zone_name = config.pop("timezone", DEFAULT_TIMEZONE)
    try:
        zone = ZoneInfo(zone_name)
    except Exception:
        raise BadSetting(f"timezone in config.json is not a known time zone: {zone_name!r}") from None

    contact = config.pop("club_contact", None)
    if contact not in (None, ""):
        contact = normalise_email(contact)
        if contact is None:
            raise BadSetting("club_contact in config.json is not an email address")

    for name in config:
        logging.warning("config.json: unknown setting %r is ignored", name)

    return Settings(
        data_dir=data_dir, port=port, organiser_email=organiser, auth=auth,
        mail_sender=environ.get("MAIL_SENDER", ""),
        import_file=environ.get("IMPORT_FILE", ""),
        timezone=zone, club_contact=contact or "", **values)


def _read_config(data_dir):
    path = os.path.join(data_dir, "config.json")
    try:
        with open(path, encoding="utf-8-sig") as handle:
            config = json.load(handle)
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as error:
        raise BadSetting(f"config.json cannot be read: {error}") from None
    if not isinstance(config, dict):
        raise BadSetting("config.json must contain a JSON object")
    return config
