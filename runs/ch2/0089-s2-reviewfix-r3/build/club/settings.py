"""Start-up settings from the environment, and club rules from DATA_DIR/config.json."""
import json
import logging
import os
import re
import threading
from dataclasses import dataclass, fields
from typing import Dict, Mapping, Optional, Tuple
from zoneinfo import ZoneInfo

from .errors import ConfigError, Invalid, StartupError
from .limits import MAX_PATH_LENGTH, MAX_SENDER_NAME_LENGTH, MAX_URL_LENGTH
from .parsing import parse_email

log = logging.getLogger(__name__)

DEFAULT_SENDER = "outbox"
SENDER_PATTERN = re.compile(r"[A-Za-z_][\w.]*:[A-Za-z_]\w*")
URL_PATTERN = re.compile(r"https?://[^\s/?#]+(/[^\s?#]*)?")
MAX_PORT = 65535


@dataclass(frozen=True)
class Environment:
    port: int
    data_dir: str
    organiser_email: str
    mail_sender: str

    @classmethod
    def parse(cls, env: Mapping[str, str]) -> "Environment":
        """Validate the environment. Raises StartupError naming the variable at fault."""
        missing = [n for n in ("PORT", "DATA_DIR", "ORGANISER_EMAIL") if not env.get(n)]
        if missing:
            raise StartupError(f"Set these environment variables first: {', '.join(missing)}")
        port = env["PORT"]
        if not re.fullmatch(r"[0-9]{1,5}", port) or not 1 <= int(port) <= MAX_PORT:
            raise StartupError(f"PORT must be a number from 1 to {MAX_PORT}, not {port!r}")
        data_dir = env["DATA_DIR"]
        if len(data_dir) > MAX_PATH_LENGTH or (
                os.path.exists(data_dir) and not os.path.isdir(data_dir)):
            raise StartupError("DATA_DIR must be the path of a folder")
        try:
            organiser = parse_email(env["ORGANISER_EMAIL"])
        except Invalid as error:
            raise StartupError(f"ORGANISER_EMAIL: {error}") from None
        sender = env.get("MAIL_SENDER") or DEFAULT_SENDER
        if sender != DEFAULT_SENDER and (
                len(sender) > MAX_SENDER_NAME_LENGTH or not SENDER_PATTERN.fullmatch(sender)):
            raise StartupError("MAIL_SENDER must be 'outbox' or 'package.module:ClassName'")
        return cls(int(port), data_dir, organiser, sender)


@dataclass(frozen=True)
class Settings:
    """The club's rules. Field names are the setting names in config.json."""
    timezone: str = "Europe/London"
    club_contact: str = ""  # empty means a current organiser
    site_url: str = "https://club.example"
    late_window_hours: int = 24
    late_offer_head_start_minutes: int = 60
    reminder_days: int = 2
    reminder_hour: int = 9
    guests_per_member: int = 1
    login_link_days: int = 7
    session_days: int = 90
    login_links_per_hour: int = 3
    mail_retry_days: int = 3
    mail_retention_days: int = 90
    log_retention_days: int = 730

    @property
    def zone(self) -> ZoneInfo:
        return ZoneInfo(self.timezone)


# Inclusive ranges for the numeric settings.
RANGES: Dict[str, Tuple[int, int]] = {
    "late_window_hours": (0, 24 * 60),
    "late_offer_head_start_minutes": (0, 24 * 60),
    "reminder_days": (0, 60),
    "reminder_hour": (0, 23),
    "guests_per_member": (0, 10),
    "login_link_days": (1, 365),
    "session_days": (1, 3650),
    "login_links_per_hour": (1, 100),
    "mail_retry_days": (0, 60),
    "mail_retention_days": (7, 3650),
    "log_retention_days": (30, 36500),
}


def _number(key: str, value: object) -> int:
    low, high = RANGES[key]
    if type(value) is not int or not low <= value <= high:
        raise ConfigError(f"{key} must be a whole number from {low} to {high}")
    return value


def _text(key: str, value: object) -> str:
    if not isinstance(value, str):
        raise ConfigError(f"{key} must be text")
    return value.strip()


def _build(given: Mapping[str, object]) -> Settings:
    known = {f.name for f in fields(Settings)}
    unknown = sorted(set(given) - known)
    if unknown:
        raise ConfigError(f"unknown setting: {', '.join(unknown)}")
    numbers = {k: _number(k, v) for k, v in given.items() if k in RANGES}
    texts = {k: _text(k, v) for k, v in given.items() if k not in RANGES}
    defaults = Settings()
    zone = texts.get("timezone") or defaults.timezone
    try:
        ZoneInfo(zone)
    except (KeyError, ValueError, OSError):  # ZoneInfoNotFoundError is a KeyError
        raise ConfigError(f"unknown timezone: {zone}") from None
    contact = texts.get("club_contact", "")
    if contact:
        try:
            contact = parse_email(contact)
        except Invalid:
            raise ConfigError("club_contact must be one email address or empty") from None
    site = texts.get("site_url", defaults.site_url).rstrip("/")
    if len(site) > MAX_URL_LENGTH or not URL_PATTERN.fullmatch(site):
        raise ConfigError("site_url must be a web address such as https://club.example")
    values: Dict[str, object] = {**numbers, "timezone": zone, "club_contact": contact,
                                 "site_url": site}
    return Settings(**values)  # type: ignore[arg-type]  # each value was checked above


def read_settings(path: str) -> Settings:
    """Read and validate config.json. Raises ConfigError."""
    try:
        with open(path, encoding="utf-8-sig") as handle:
            given = json.load(handle)
    except (OSError, ValueError, RecursionError) as error:
        raise ConfigError(f"cannot read {path}: {error}") from None
    if not isinstance(given, dict):
        raise ConfigError("config.json must hold a JSON object")
    return _build(given)


class SettingsSource:
    """Re-reads config.json on use, so edits need no restart.

    A rejected edit leaves the last accepted settings in force, and `problem` says why
    until the file is fixed. At start-up there is nothing to keep, so it raises.
    """

    def __init__(self, data_dir: str) -> None:
        """Create config.json if absent. Raises ConfigError or OSError."""
        self.path = os.path.join(data_dir, "config.json")
        if not os.path.exists(self.path):
            defaults = Settings()
            with open(self.path, "w", encoding="utf-8") as handle:
                json.dump({f.name: getattr(defaults, f.name) for f in fields(Settings)},
                          handle, indent=2)
        self._lock = threading.Lock()
        self._last_accepted = read_settings(self.path)
        self.problem: Optional[str] = None

    def current(self) -> Settings:
        with self._lock:
            try:
                self._last_accepted = read_settings(self.path)
                self.problem = None
            except ConfigError as error:
                if str(error) != self.problem:
                    log.error("config.json rejected, previous settings stay in force: %s", error)
                self.problem = str(error)
            return self._last_accepted
