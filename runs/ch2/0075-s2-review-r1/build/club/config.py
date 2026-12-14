"""Club settings, read once at startup from DATA_DIR/config.json (all optional)."""

import json
import logging
import string
from dataclasses import dataclass, field
from pathlib import Path
from zoneinfo import ZoneInfo

from . import messages

log = logging.getLogger(__name__)

DEFAULT_ZONE = "Europe/London"


class ConfigError(Exception):
    pass


@dataclass(frozen=True)
class Config:
    zone: ZoneInfo = field(default_factory=lambda: ZoneInfo(DEFAULT_ZONE))
    late_window_hours: float = 24
    reminder_days: int = 2
    reminder_hour: int = 9
    login_url: str = "https://club.example/login"
    club_name: str = "The walking club"
    contact_email: str = ""
    emails: dict = field(default_factory=dict)
    backup_dir: Path = None
    backup_hours: float = 24
    backup_keep: int = 14


def _number(settings, key, default, low, high, whole=False):
    value = settings.get(key, default)
    allowed = (int,) if whole else (int, float)
    if type(value) not in allowed or not low <= value <= high:
        kind = "a whole number" if whole else "a number"
        raise ConfigError(f"{key} must be {kind} from {low} to {high}")
    return value


def _text(settings, key, default):
    value = settings.get(key, default)
    if not isinstance(value, str) or not value.isprintable():
        raise ConfigError(f"{key} must be one line of text")
    return value.strip() or default


def _zone(settings):
    """A missing or mistyped zone must not stop the service."""
    name = settings.get("timezone", DEFAULT_ZONE)
    try:
        return ZoneInfo(name)
    except Exception:  # ZoneInfo fails in several ways on bad input
        log.error("unknown timezone %r in config.json; using %s", name, DEFAULT_ZONE)
        return ZoneInfo(DEFAULT_ZONE)


def _emails(settings):
    """Replacement wording: {"booked": {"subject": "...", "body": "..."}}."""
    emails = settings.get("emails", {})
    if not isinstance(emails, dict):
        raise ConfigError("emails must be an object")
    for name, wording in emails.items():
        if name not in messages.DEFAULTS:
            raise ConfigError(f"emails: there is no email called {name!r}")
        if not isinstance(wording, dict) or not set(wording) <= {"subject", "body"}:
            raise ConfigError(f"emails.{name} may only have a subject and a body")
        for part, template in wording.items():
            try:
                used = {f for _, f, _, _ in string.Formatter().parse(template) if f is not None}
                if used <= messages.PLACEHOLDERS:
                    template.format_map(dict.fromkeys(messages.PLACEHOLDERS, "x"))
            except (TypeError, ValueError, KeyError, AttributeError):
                raise ConfigError(f"emails.{name}.{part} is not a valid template") from None
            if not used <= messages.PLACEHOLDERS:
                raise ConfigError(
                    f"emails.{name}.{part} may only use {{club}}, {{name}} and {{title}}"
                )
            if part == "subject" and not template.isprintable():
                raise ConfigError(f"emails.{name}.subject must be one line")
    return emails


def load(data_dir):
    try:
        settings = json.loads((data_dir / "config.json").read_text(encoding="utf-8"))
    except FileNotFoundError:
        settings = {}
    except (OSError, ValueError) as error:
        raise ConfigError(f"cannot read config.json: {error}") from None
    if not isinstance(settings, dict):
        raise ConfigError("config.json must hold a JSON object")

    known = set(Config.__dataclass_fields__) - {"zone"} | {"timezone"}
    for key in settings.keys() - known:
        log.warning("config.json: ignoring unknown setting %r", key)

    defaults = Config()
    backup_dir = _text(settings, "backup_dir", "")
    return Config(
        zone=_zone(settings),
        late_window_hours=_number(settings, "late_window_hours", 24, 0, 24 * 30),
        reminder_days=_number(settings, "reminder_days", 2, 0, 30, whole=True),
        reminder_hour=_number(settings, "reminder_hour", 9, 0, 23, whole=True),
        login_url=_text(settings, "login_url", defaults.login_url),
        club_name=_text(settings, "club_name", defaults.club_name),
        contact_email=_text(settings, "contact_email", ""),
        emails=_emails(settings),
        backup_dir=Path(backup_dir) if backup_dir else data_dir / "backups",
        backup_hours=_number(settings, "backup_hours", 24, 1, 24 * 30),
        backup_keep=_number(settings, "backup_keep", 14, 1, 1000, whole=True),
    )
