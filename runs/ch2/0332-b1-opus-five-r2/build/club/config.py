"""Settings: environment variables plus ``DATA_DIR/config.json``.

The club's rule numbers live in ``config.json`` so the committee can change
them without touching code (client answer Q53). A changed setting takes effect
after a restart. If any setting is invalid the service refuses to start and
names it (plan item 50).
"""

import importlib
import json
import os
from dataclasses import dataclass, field
from typing import Optional
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .validate import looks_like_email, normalise_email


class ConfigError(Exception):
    """A setting is invalid; the message names it."""


@dataclass(frozen=True)
class WholeNumber:
    default: int
    minimum: int
    maximum: Optional[int] = None
    help: str = ""

    def check(self, name, value):
        if isinstance(value, bool) or not isinstance(value, int):
            raise ConfigError(f"setting '{name}' must be a whole number, not {value!r}")
        if value < self.minimum or (self.maximum is not None and value > self.maximum):
            upper = f" and at most {self.maximum}" if self.maximum is not None else ""
            raise ConfigError(f"setting '{name}' must be at least {self.minimum}{upper}, not {value}")
        return value


# Every agreed config.json setting except `timezone` and `club_contact`,
# which are checked separately below.
NUMBERS = {
    "late_window_hours": WholeNumber(24, 0, help="hours before a trip when freed places are offered, not given"),
    "reminder_days": WholeNumber(2, 0, help="days before a trip the reminder goes"),
    "reminder_hour": WholeNumber(9, 0, 23, help="club-time hour the reminder goes"),
    "guest_limit": WholeNumber(1, 0, 1, help="guests a member may bring on one trip"),
    "login_link_days": WholeNumber(7, 1, help="days a login link works"),
    "session_days": WholeNumber(90, 1, help="days a login lasts"),
    "login_links_per_hour": WholeNumber(3, 1, help="login links per address per hour"),
    "mail_retry_hours": WholeNumber(24, 0, help="hours a failed email is retried"),
}

DEFAULT_TIMEZONE = "Europe/London"
KNOWN_SETTINGS = set(NUMBERS) | {"timezone", "club_contact"}
AUTH_MODES = ("link", "header")


@dataclass
class Settings:
    port: int
    data_dir: str
    organiser_email: Optional[str]
    auth: str
    mail_sender: Optional[str]
    import_file: Optional[str]
    timezone_name: str
    timezone: ZoneInfo
    club_contact: Optional[str]
    late_window_hours: int
    reminder_days: int
    reminder_hour: int
    guest_limit: int
    login_link_days: int
    session_days: int
    login_links_per_hour: int
    mail_retry_hours: int
    template_dir: str = field(default="templates")


def load_settings(environ=None, template_dir=None):
    """Read and check every setting. Raises ConfigError naming a bad one."""
    env = os.environ if environ is None else environ

    port_text = env.get("PORT", "").strip()
    if not port_text:
        raise ConfigError("environment variable PORT must be set to the port to listen on")
    try:
        port = int(port_text)
    except ValueError:
        raise ConfigError(f"environment variable PORT must be a port number, not {port_text!r}") from None
    if not 0 <= port <= 65535:
        raise ConfigError(f"environment variable PORT must be between 0 and 65535, not {port}")

    data_dir = env.get("DATA_DIR", "").strip() or "data"
    data_dir = os.path.abspath(data_dir)

    organiser_email = env.get("ORGANISER_EMAIL", "").strip() or None
    if organiser_email is not None:
        if not looks_like_email(organiser_email):
            raise ConfigError(f"environment variable ORGANISER_EMAIL is not an email address: {organiser_email!r}")
        organiser_email = normalise_email(organiser_email)

    auth = env.get("AUTH", "").strip().lower() or "link"
    if auth not in AUTH_MODES:
        raise ConfigError(f"environment variable AUTH must be 'link' or 'header', not {auth!r}")

    mail_sender = env.get("MAIL_SENDER", "").strip() or None
    if mail_sender == "outbox":
        mail_sender = None

    import_file = env.get("IMPORT_FILE", "").strip() or None

    values = _read_config_file(os.path.join(data_dir, "config.json"))

    unknown = sorted(set(values) - KNOWN_SETTINGS)
    if unknown:
        raise ConfigError(
            f"unknown setting '{unknown[0]}' in config.json (known settings: {', '.join(sorted(KNOWN_SETTINGS))})"
        )

    numbers = {}
    for name, rule in NUMBERS.items():
        numbers[name] = rule.check(name, values[name]) if values.get(name) is not None else rule.default

    tz_name = values.get("timezone")
    if tz_name is None:
        tz_name = DEFAULT_TIMEZONE
    if not isinstance(tz_name, str) or not tz_name.strip():
        raise ConfigError(f"setting 'timezone' must be a time zone name such as Europe/London, not {tz_name!r}")
    try:
        zone = ZoneInfo(tz_name.strip())
    except (ZoneInfoNotFoundError, ValueError):
        raise ConfigError(f"setting 'timezone' is not a known time zone: {tz_name!r}") from None

    club_contact = values.get("club_contact")
    if club_contact is not None:
        if not looks_like_email(club_contact):
            raise ConfigError(f"setting 'club_contact' must be one email address, not {club_contact!r}")
        club_contact = normalise_email(club_contact)

    return Settings(
        port=port,
        data_dir=data_dir,
        organiser_email=organiser_email,
        auth=auth,
        mail_sender=mail_sender,
        import_file=import_file,
        timezone_name=tz_name.strip(),
        timezone=zone,
        club_contact=club_contact,
        template_dir=template_dir or default_template_dir(),
        **numbers,
    )


def default_template_dir():
    """``templates/`` next to server.py, whatever the working directory."""
    return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "templates")


def load_mail_sender(module_name):
    """Import the MAIL_SENDER module and return its ``send`` function."""
    try:
        module = importlib.import_module(module_name)
    except Exception as exc:  # any import failure means a bad setting
        raise ConfigError(f"environment variable MAIL_SENDER: cannot import module {module_name!r}: {exc}") from None
    send = getattr(module, "send", None)
    if not callable(send):
        raise ConfigError(f"environment variable MAIL_SENDER: module {module_name!r} has no send(message) function")
    return send


def _read_config_file(path):
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read()
    except FileNotFoundError:
        return {}
    except OSError as exc:
        raise ConfigError(f"cannot read {path}: {exc}") from None
    if not text.strip():
        return {}
    try:
        values = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ConfigError(f"{path} is not valid JSON: {exc}") from None
    if not isinstance(values, dict):
        raise ConfigError(f"{path} must hold a JSON object of settings")
    return values
