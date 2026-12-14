"""Everything that can be changed without editing code: environment and DATA_DIR/config.json.

Read once at start-up, so changes take effect on restart.
"""
import importlib
import json
import os
from dataclasses import dataclass
from pathlib import Path
from zoneinfo import ZoneInfo

from .errors import StartupError

NUMBERS = {
    "late_window_hours": 24,
    "reminder_days": 2,
    "reminder_hour": 9,
    "empty_place_alert_hours": 6,
}


@dataclass(frozen=True)
class Settings:
    data_dir: Path
    port: int
    organiser_email: str
    auth: str
    import_file: str
    send_mail: object
    timezone: ZoneInfo
    club_contact: str
    late_window_hours: int
    reminder_days: int
    reminder_hour: int
    empty_place_alert_hours: int


def load(env=os.environ):
    if not env.get("DATA_DIR"):
        raise StartupError("Set DATA_DIR to the folder where data should be kept.")
    try:
        port = int(env.get("PORT", ""))
    except ValueError:
        raise StartupError("Set PORT to the port number to listen on.") from None
    auth = env.get("AUTH") or "link"
    if auth not in ("link", "header"):
        raise StartupError("AUTH must be 'link' or 'header'.")
    data_dir = Path(env["DATA_DIR"]).resolve()
    return Settings(
        data_dir=data_dir,
        port=port,
        organiser_email=env.get("ORGANISER_EMAIL", ""),
        auth=auth,
        import_file=env.get("IMPORT_FILE", ""),
        send_mail=_mail_sender(env.get("MAIL_SENDER") or "club.outbox"),
        **_config(data_dir / "config.json"),
    )


def _mail_sender(name):
    try:
        send = importlib.import_module(name).send
    except (ImportError, AttributeError) as error:
        raise StartupError(f"MAIL_SENDER={name} must be an importable module with send(message): {error}")
    if not callable(send):
        raise StartupError(f"MAIL_SENDER={name}: send is not a function.")
    return send


def _config(path):
    try:
        config = json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        config = {}
    except (OSError, ValueError) as error:
        raise StartupError(f"Cannot read {path}: {error}")
    if not isinstance(config, dict):
        raise StartupError(f"{path} must contain a JSON object.")

    values = {}
    for name, default in NUMBERS.items():
        value = config.get(name, default)
        if type(value) is not int or not 0 <= value <= 100_000:
            raise StartupError(f"{path}: {name} must be a whole number of 0 or more.")
        values[name] = value
    if values["reminder_hour"] > 23:
        raise StartupError(f"{path}: reminder_hour must be from 0 to 23.")

    contact = config.get("club_contact") or ""
    if not isinstance(contact, str):
        raise StartupError(f"{path}: club_contact must be one email address.")
    values["club_contact"] = contact.strip()

    zone = config.get("timezone") or "Europe/London"
    try:
        values["timezone"] = ZoneInfo(zone)
    except Exception:
        raise StartupError(f"{path}: unknown timezone {zone!r}.")
    return values
