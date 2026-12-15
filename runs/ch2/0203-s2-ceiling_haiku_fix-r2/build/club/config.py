"""Settings: the environment the server starts with, and the club's own values in config.json."""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field, fields
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .errors import StartupError

CONFIG_FILE = "config.json"
AUTH_MODES = ("link", "header")
_EMAIL = re.compile(r"^[^@]+@[^@]+\.[^@]+$")


def normalise_email(text):
    """Addresses are compared ignoring case and spaces, so store them that way."""
    return "".join(text.split()).lower()


def is_email(text):
    return bool(_EMAIL.match(text))


@dataclass
class Config:
    """The club's values. Read once at start; change them by editing config.json and restarting."""

    club_name: str = "The club"
    timezone: str = "Europe/London"
    reminder_days: int = 2
    reminder_hour: int = 9
    late_window_hours: float = 24
    guest_limit: int = 1
    empty_place_alert_hours: float = 6
    claim_hours: float = 24
    club_contact: str | None = None
    site_url: str = "https://club.example"
    zone: ZoneInfo | None = field(default=None, init=False, repr=False)

    def __post_init__(self):
        self.zone = ZoneInfo(self.timezone)

    @classmethod
    def load(cls, data_dir):
        """Read DATA_DIR/config.json. Returns (config, warnings). Raises StartupError if it is wrong."""
        path = os.path.join(data_dir, CONFIG_FILE)
        if not os.path.exists(path):
            return cls(), []
        try:
            with open(path, encoding="utf-8") as handle:
                raw = json.load(handle)
        except (OSError, ValueError) as exc:
            raise StartupError(f"{CONFIG_FILE} cannot be read ({exc}). Fix the file or remove it.") from exc
        if not isinstance(raw, dict):
            raise StartupError(f"{CONFIG_FILE} must hold one JSON object of settings.")

        known = {f.name for f in fields(cls) if f.init}
        warnings = [f"{CONFIG_FILE}: unknown setting {key!r} is ignored."
                    for key in raw if key not in known]
        values = {key: value for key, value in raw.items() if key in known}

        contact = values.get("club_contact")
        if contact is not None:
            contact = normalise_email(str(contact))
            if not is_email(contact):
                raise StartupError(f"{CONFIG_FILE}: club_contact must be an email address.")

        defaults = cls()
        config = cls(
            club_name=_text(values, "club_name", defaults.club_name),
            timezone=_zone_name(values, defaults.timezone),
            reminder_days=_whole(values, "reminder_days", defaults.reminder_days, 0, 365),
            reminder_hour=_whole(values, "reminder_hour", defaults.reminder_hour, 0, 23),
            late_window_hours=_hours(values, "late_window_hours", defaults.late_window_hours),
            guest_limit=_whole(values, "guest_limit", defaults.guest_limit, 0, 1),
            empty_place_alert_hours=_hours(values, "empty_place_alert_hours",
                                           defaults.empty_place_alert_hours),
            claim_hours=_hours(values, "claim_hours", defaults.claim_hours),
            club_contact=contact,
            site_url=_text(values, "site_url", defaults.site_url).rstrip("/"),
        )
        return config, warnings


def _text(values, key, default):
    value = values.get(key, default)
    if not isinstance(value, str) or not value.strip():
        raise StartupError(f"{CONFIG_FILE}: {key} must be some text.")
    return value.strip()


def _whole(values, key, default, low, high):
    value = values.get(key, default)
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise StartupError(f"{CONFIG_FILE}: {key} must be a whole number from {low} to {high}.")
    return value


def _hours(values, key, default):
    value = values.get(key, default)
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
        raise StartupError(f"{CONFIG_FILE}: {key} must be a number of hours, zero or more.")
    return value


def _zone_name(values, default):
    name = _text(values, "timezone", default)
    try:
        ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise StartupError(
            f"{CONFIG_FILE}: the time zone {name!r} is not known. Use a name such as Europe/London."
        ) from exc
    return name


@dataclass(frozen=True)
class Settings:
    """What the environment variables ask for."""

    port: int
    data_dir: str
    organiser_email: str | None
    auth_mode: str
    mail_sender: str | None
    import_file: str | None


def load_settings(env, root):
    """Read PORT, DATA_DIR, ORGANISER_EMAIL, AUTH, MAIL_SENDER and IMPORT_FILE from env."""
    port_text = env.get("PORT", "8000").strip()
    if not port_text.isdigit() or not 1 <= int(port_text) <= 65535:
        raise StartupError("PORT must be a port number from 1 to 65535.")

    organiser = env.get("ORGANISER_EMAIL", "").strip() or None
    if organiser is not None:
        organiser = normalise_email(organiser)
        if not is_email(organiser):
            raise StartupError("ORGANISER_EMAIL is not an email address.")

    auth_mode = env.get("AUTH", "").strip() or "link"
    if auth_mode not in AUTH_MODES:
        raise StartupError("AUTH must be either link or header.")

    data_dir = env.get("DATA_DIR", "").strip() or os.path.join(root, "data")
    import_file = env.get("IMPORT_FILE", "").strip() or None

    return Settings(
        port=int(port_text),
        data_dir=os.path.abspath(data_dir),
        organiser_email=organiser,
        auth_mode=auth_mode,
        mail_sender=env.get("MAIL_SENDER", "").strip() or None,
        import_file=os.path.abspath(import_file) if import_file else None,
    )
