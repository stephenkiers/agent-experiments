"""Start-up settings.

Two sources, both read once at start-up (a change takes effect on restart):

* Environment variables: ``PORT``, ``DATA_DIR``, ``ORGANISER_EMAIL``,
  ``MAIL_SENDER``, ``AUTH`` and ``IMPORT_FILE``.
* ``DATA_DIR/config.json``: the club's rules, which the committee may change.
  Every key is optional; anything left out takes the default in ``CONFIG``.

Anything invalid stops the server from starting, with a message naming each
bad setting.  Unknown keys in config.json are refused too, so a misspelt
setting cannot silently fall back to its default.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .validate import is_email, normalise_email


class SettingsError(Exception):
    """One or more settings are invalid; ``problems`` lists one sentence each."""

    def __init__(self, problems):
        super().__init__("; ".join(problems))
        self.problems = problems


def _whole(minimum, maximum=None):
    def check(value):
        if type(value) is not int or value < minimum or (maximum is not None and value > maximum):
            if maximum is None:
                return f"must be a whole number of {minimum} or more"
            return f"must be a whole number from {minimum} to {maximum}"
        return None
    return check


def _timezone(value):
    if not isinstance(value, str) or not value.strip():
        return "must be a time zone name such as \"Europe/London\""
    try:
        ZoneInfo(value)
    except (ZoneInfoNotFoundError, ValueError):
        return f"is not a known time zone name (for example \"Europe/London\")"
    return None


def _optional_email(value):
    if value is None or is_email(value):
        return None
    return "must be an email address, or null to use the first organiser's address"


# name -> (default, check).  A check returns None if the value is fine, or the
# end of a sentence saying what is wrong.
CONFIG = {
    "timezone": ("Europe/London", _timezone),
    "late_window_hours": (24, _whole(0)),
    "reminder_days": (2, _whole(0)),
    "reminder_hour": (9, _whole(0, 23)),
    "club_contact": (None, _optional_email),
    "guest_limit": (1, _whole(0, 1)),
    "login_link_days": (7, _whole(1)),
    "session_days": (90, _whole(1)),
    "login_links_per_hour": (3, _whole(1)),
    "mail_retry_hours": (24, _whole(0)),
}


@dataclass(frozen=True)
class Config:
    """The club's rules from config.json, with defaults filled in."""

    timezone: str
    late_window_hours: int
    reminder_days: int
    reminder_hour: int
    club_contact: str | None
    guest_limit: int
    login_link_days: int
    session_days: int
    login_links_per_hour: int
    mail_retry_hours: int

    @property
    def zone(self):
        return ZoneInfo(self.timezone)


AUTH_MODES = ("link", "header")


@dataclass(frozen=True)
class Settings:
    port: int
    data_dir: str
    organiser_email: str | None
    auth: str               # "link" (emailed login links) or "header" (X-Member-Email)
    mail_sender: str | None  # importable module name, or None for the outbox
    import_file: str | None
    config: Config


def load_config(data_dir):
    """Read and check DATA_DIR/config.json.  Raises SettingsError."""
    path = os.path.join(data_dir, "config.json")
    raw = {}
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as handle:
                raw = json.load(handle)
        except (OSError, ValueError) as error:
            raise SettingsError([f"{path} could not be read as JSON: {error}"])
        if not isinstance(raw, dict):
            raise SettingsError([f"{path} must hold a JSON object of settings"])

    problems = [f"config.json: unknown setting '{name}'" for name in raw if name not in CONFIG]
    values = {}
    for name, (default, check) in CONFIG.items():
        value = raw.get(name, default)
        problem = check(value)
        if problem:
            problems.append(f"config.json: '{name}' {problem} (got {json.dumps(value)})")
        values[name] = value
    if problems:
        raise SettingsError(problems)
    if values["club_contact"] is not None:
        values["club_contact"] = normalise_email(values["club_contact"])
    return Config(**values)


def load_settings(environ):
    """Read the environment and config.json.  Raises SettingsError."""
    problems = []

    port_text = environ.get("PORT", "8000").strip()
    port = int(port_text) if port_text.isdigit() else 0
    if not 1 <= port <= 65535:
        problems.append(f"PORT must be a port number from 1 to 65535 (got {port_text!r})")

    data_dir = os.path.abspath(environ.get("DATA_DIR", "").strip() or "data")
    if os.path.exists(data_dir) and not os.path.isdir(data_dir):
        problems.append(f"DATA_DIR {data_dir!r} exists but is not a folder")

    organiser_email = environ.get("ORGANISER_EMAIL", "").strip() or None
    if organiser_email is not None:
        if is_email(organiser_email):
            organiser_email = normalise_email(organiser_email)
        else:
            problems.append(f"ORGANISER_EMAIL must be an email address (got {organiser_email!r})")

    auth = environ.get("AUTH", "").strip() or "link"
    if auth not in AUTH_MODES:
        problems.append(f"AUTH must be 'link' or 'header' (got {auth!r})")

    mail_sender = environ.get("MAIL_SENDER", "").strip() or None
    if mail_sender == "outbox":
        mail_sender = None

    import_file = environ.get("IMPORT_FILE", "").strip() or None

    config = None
    if os.path.isdir(data_dir) or not os.path.exists(data_dir):
        try:
            config = load_config(data_dir)
        except SettingsError as error:
            problems.extend(error.problems)

    if problems:
        raise SettingsError(problems)
    return Settings(port=port, data_dir=data_dir, organiser_email=organiser_email,
                    auth=auth, mail_sender=mail_sender, import_file=import_file,
                    config=config)
