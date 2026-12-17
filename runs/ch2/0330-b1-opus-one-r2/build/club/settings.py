"""Settings, from environment variables and DATA_DIR/config.json.

Environment (how the service is run):
    PORT             port to listen on, on 127.0.0.1 (required)
    DATA_DIR         folder for everything the service saves (default ./data)
    ORGANISER_EMAIL  the club's first organiser, created on the very first start
    MAIL_SENDER      importable Python module with send(message); unset = write to DATA_DIR/outbox
    AUTH             "link" (emailed login links, default) or "header" (trust X-Member-Email)
    IMPORT_FILE      an export file to fill a brand-new, empty server from

DATA_DIR/config.json (the club's rules, the numbers the committee may change):
    see CONFIG_DEFAULTS below. A missing file is created with the defaults.

Any invalid setting stops the service from starting, with a message naming it.
Changes take effect when the service is restarted.
"""

import json
import os
from dataclasses import dataclass
from typing import Optional
from zoneinfo import ZoneInfo

from .emails import is_email

CONFIG_DEFAULTS = {
    "late_window_hours": 24,     # in the last N hours freed places are offered, not handed out
    "reminder_days": 2,          # reminder goes this many days before the trip...
    "reminder_hour": 9,          # ...at this hour, club time
    "timezone": "Europe/London",
    "club_contact": None,        # reply address when a trip has no contacts; None = first organiser
    "guest_limit": 1,            # guests a member may bring on one trip (0 or 1)
    "login_link_days": 7,
    "session_days": 90,
    "login_links_per_hour": 3,   # per address, members or not
    "mail_retry_hours": 24,      # keep retrying a failed email this long
}


class ConfigError(Exception):
    """A setting is missing or invalid; the service must not start."""


def _whole(low, high=None):
    def check(value):
        if isinstance(value, bool) or not isinstance(value, int):
            return "must be a whole number"
        if value < low or (high is not None and value > high):
            return f"must be from {low} to {high}" if high is not None else f"must be at least {low}"
        return None
    return check


def _timezone(value):
    if not isinstance(value, str):
        return "must be a time zone name such as Europe/London"
    try:
        ZoneInfo(value)
    except Exception:
        return f"'{value}' is not a known time zone (for example Europe/London)"
    return None


def _optional_email(value):
    if value is None:
        return None
    if not isinstance(value, str) or not is_email(value.strip()):
        return "must be an email address, or null to use the first organiser's address"
    return None


CONFIG_CHECKS = {
    "late_window_hours": _whole(0),
    "reminder_days": _whole(0),
    "reminder_hour": _whole(0, 23),
    "timezone": _timezone,
    "club_contact": _optional_email,
    "guest_limit": _whole(0, 1),
    "login_link_days": _whole(1),
    "session_days": _whole(1),
    "login_links_per_hour": _whole(1),
    "mail_retry_hours": _whole(0),
}


@dataclass
class Settings:
    port: int
    data_dir: str
    organiser_email: Optional[str]
    mail_sender: Optional[str]
    auth: str
    import_file: Optional[str]
    config: dict

    @property
    def tz(self):
        return ZoneInfo(self.config["timezone"])


def load_settings(environ):
    port_text = environ.get("PORT", "").strip()
    if not port_text.isdigit() or not 0 < int(port_text) < 65536:
        raise ConfigError("PORT must be set to a port number, for example PORT=8000")

    data_dir = os.path.abspath(environ.get("DATA_DIR") or "data")
    os.makedirs(data_dir, exist_ok=True)

    organiser_email = (environ.get("ORGANISER_EMAIL") or "").strip() or None
    if organiser_email and not is_email(organiser_email):
        raise ConfigError(f"ORGANISER_EMAIL is not an email address: {organiser_email!r}")

    auth = (environ.get("AUTH") or "link").strip().lower()
    if auth not in ("link", "header"):
        raise ConfigError("AUTH must be 'link' or 'header'")

    import_file = (environ.get("IMPORT_FILE") or "").strip() or None
    if import_file and not os.path.isfile(import_file):
        raise ConfigError(f"IMPORT_FILE does not exist: {import_file}")

    return Settings(
        port=int(port_text),
        data_dir=data_dir,
        organiser_email=organiser_email,
        mail_sender=(environ.get("MAIL_SENDER") or "").strip() or None,
        auth=auth,
        import_file=import_file,
        config=load_config(os.path.join(data_dir, "config.json")),
    )


def load_config(path):
    """Read config.json (creating it with the defaults if missing) and check every value."""
    if not os.path.exists(path):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(CONFIG_DEFAULTS, f, indent=2)
            f.write("\n")
        return dict(CONFIG_DEFAULTS)

    try:
        with open(path, encoding="utf-8") as f:
            given = json.load(f)
    except (OSError, ValueError) as e:
        raise ConfigError(f"{path} is not valid JSON: {e}") from e
    if not isinstance(given, dict):
        raise ConfigError(f"{path} must hold a JSON object of settings")

    unknown = sorted(set(given) - set(CONFIG_DEFAULTS))
    if unknown:
        raise ConfigError(f"unknown setting {unknown[0]!r} in {path}; known settings are: "
                          + ", ".join(CONFIG_DEFAULTS))

    config = dict(CONFIG_DEFAULTS)
    config.update(given)
    for name, check in CONFIG_CHECKS.items():
        problem = check(config[name])
        if problem:
            raise ConfigError(f"setting {name!r} in {path} {problem} (got {config[name]!r})")
    if config["club_contact"]:
        config["club_contact"] = config["club_contact"].strip()
    return config
