"""Settings: DATA_DIR/config.json (club rules) and the environment (how to run).

Every problem raises ConfigError naming the setting, and the server does not start.
Changes take effect after a restart.
"""

import importlib
import json
import os
from dataclasses import dataclass, fields
from zoneinfo import ZoneInfo

from .members import looks_like_email


class ConfigError(Exception):
    pass


@dataclass(frozen=True)
class Config:
    """The contents of config.json, with the agreed defaults."""

    timezone: str = "Europe/London"
    late_window_hours: int = 24
    reminder_days: int = 2
    reminder_hour: int = 9
    club_contact: str = None  # None: use members.club_contact()
    guest_limit: int = 1
    login_link_days: int = 7
    session_days: int = 90
    login_links_per_hour: int = 3
    mail_retry_hours: int = 24

    @property
    def zone(self):
        return ZoneInfo(self.timezone)


# Whole-number settings: (lowest, highest). The upper bounds only stop nonsense
# that would overflow date arithmetic later.
_NUMBERS = {
    "late_window_hours": (0, 8760),
    "reminder_days": (0, 365),
    "reminder_hour": (0, 23),
    "guest_limit": (0, 1),
    "login_link_days": (1, 3650),
    "session_days": (1, 3650),
    "login_links_per_hour": (1, 1000),
    "mail_retry_hours": (0, 8760),
}


@dataclass(frozen=True)
class Environment:
    port: int
    data_dir: str
    organiser_email: str  # may be None once an organiser exists
    auth: str             # "link" or "header"
    mail_sender: object   # the plug-in module's send function, or None for the outbox
    import_file: str      # may be None


def load_config(data_dir):
    path = os.path.join(data_dir, "config.json")
    try:
        with open(path, encoding="utf-8-sig") as handle:
            raw = json.load(handle)
    except FileNotFoundError:
        return Config()
    except (OSError, ValueError) as error:
        raise ConfigError(f"config.json cannot be read as JSON: {error}") from None
    if not isinstance(raw, dict):
        raise ConfigError("config.json must contain a JSON object")

    known = {field.name for field in fields(Config)}
    for name, value in raw.items():
        if name not in known:
            raise ConfigError(f"config.json: unknown setting '{name}'")
        _check(name, value)
    return Config(**raw)


def _check(name, value):
    if name in _NUMBERS:
        low, high = _NUMBERS[name]
        # type() rather than isinstance(): true/false must not pass as 1/0.
        if type(value) is not int or not low <= value <= high:
            raise ConfigError(
                f"config.json: '{name}' must be a whole number from {low} to {high}")
    elif name == "timezone":
        try:
            if not isinstance(value, str):
                raise ValueError
            ZoneInfo(value)
        except (KeyError, ValueError, OSError):
            raise ConfigError(
                f"config.json: 'timezone' is not a known time zone: {value!r}") from None
    elif name == "club_contact":
        if not looks_like_email(value):
            raise ConfigError("config.json: 'club_contact' must be one email address")


def load_environment(environ):
    port = environ.get("PORT", "")
    if not (port.isascii() and port.isdigit() and len(port) <= 5 and 0 < int(port) < 65536):
        raise ConfigError("PORT must be set to a port number")
    data_dir = environ.get("DATA_DIR", "")
    if not data_dir:
        raise ConfigError("DATA_DIR must be set")
    organiser_email = environ.get("ORGANISER_EMAIL", "").strip() or None
    if organiser_email and not looks_like_email(organiser_email):
        raise ConfigError("ORGANISER_EMAIL is not an email address")
    auth = environ.get("AUTH", "") or "link"
    if auth not in ("link", "header"):
        raise ConfigError("AUTH must be 'link' or 'header'")
    return Environment(
        port=int(port),
        data_dir=os.path.abspath(data_dir),
        organiser_email=organiser_email,
        auth=auth,
        mail_sender=_load_sender(environ.get("MAIL_SENDER", "")),
        import_file=environ.get("IMPORT_FILE") or None,
    )


def _load_sender(name):
    if name in ("", "outbox"):
        return None
    try:
        send = importlib.import_module(name).send
    except Exception as error:  # a plug-in can fail to import in any way
        raise ConfigError(f"MAIL_SENDER '{name}' cannot be loaded: {error!r}") from None
    if not callable(send):
        raise ConfigError(f"MAIL_SENDER '{name}' has no send(message) function")
    return send
