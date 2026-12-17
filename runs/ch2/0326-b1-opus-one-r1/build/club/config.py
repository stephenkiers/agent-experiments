"""Settings.

Two kinds of setting:

* Environment variables, which say how the service is run: ``PORT``,
  ``DATA_DIR``, ``ORGANISER_EMAIL``, ``AUTH``, ``MAIL_SENDER``, ``IMPORT_FILE``.
* Club rules, which the committee may change, in ``DATA_DIR/config.json``.
  If the file is missing it is created with the defaults so they can be seen
  and edited. Changes take effect when the service is restarted.

An invalid setting stops the service from starting, with a message naming it.
"""

import json
import os
import zoneinfo
from dataclasses import dataclass

from .emails import normalise_email, looks_like_email


class ConfigError(Exception):
    pass


# name -> (default, check, description of a valid value)
def _whole(minimum, maximum=None):
    def check(v):
        if isinstance(v, bool) or not isinstance(v, int):
            return False
        return v >= minimum and (maximum is None or v <= maximum)
    return check


def _number(minimum):
    def check(v):
        return not isinstance(v, bool) and isinstance(v, (int, float)) and v >= minimum
    return check


def _timezone(v):
    if not isinstance(v, str) or not v:
        return False
    try:
        zoneinfo.ZoneInfo(v)
        return True
    except (zoneinfo.ZoneInfoNotFoundError, ValueError):
        return False


def _optional_email(v):
    return v is None or (isinstance(v, str) and looks_like_email(normalise_email(v)))


CLUB_RULES = {
    "timezone": ("Europe/London", _timezone, "a time zone name such as Europe/London"),
    "reminder_days": (2, _whole(0), "a whole number of days, 0 or more"),
    "reminder_hour": (9, _whole(0, 23), "a whole hour from 0 to 23"),
    "late_window_hours": (24, _number(0), "a number of hours, 0 or more"),
    "guest_limit": (1, _whole(0, 1), "0 or 1"),
    "login_link_days": (7, _whole(1), "a whole number of days, at least 1"),
    "session_days": (90, _whole(1), "a whole number of days, at least 1"),
    "login_links_per_hour": (3, _whole(1), "a whole number, at least 1"),
    "mail_retry_hours": (24, _whole(0), "a whole number of hours, 0 or more"),
    "club_contact": (None, _optional_email, "an email address, or null"),
    "login_url": ("https://club.example/login", lambda v: isinstance(v, str) and v.startswith("http"),
                  "a web address starting with http"),
}


@dataclass
class Settings:
    port: int
    data_dir: str
    organiser_email: str
    auth: str
    mail_sender: str
    import_file: str
    timezone: str
    reminder_days: int
    reminder_hour: int
    late_window_hours: float
    guest_limit: int
    login_link_days: int
    session_days: int
    login_links_per_hour: int
    mail_retry_hours: int
    club_contact: str
    login_url: str

    @property
    def tz(self):
        return zoneinfo.ZoneInfo(self.timezone)


def load_club_rules(data_dir, log):
    path = os.path.join(data_dir, "config.json")
    rules = {}
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as f:
                rules = json.load(f)
        except (OSError, ValueError) as e:
            raise ConfigError(f"{path} is not valid JSON: {e}")
        if not isinstance(rules, dict):
            raise ConfigError(f"{path} must hold a JSON object")
    else:
        defaults = {k: d for k, (d, _, _) in CLUB_RULES.items()}
        with open(path, "w", encoding="utf-8") as f:
            json.dump(defaults, f, indent=2)
            f.write("\n")

    values = {}
    for name, (default, check, meaning) in CLUB_RULES.items():
        value = rules.get(name, default)
        if not check(value):
            raise ConfigError(f"Setting {name} in config.json must be {meaning}, not {value!r}")
        values[name] = value
    for name in rules:
        if name not in CLUB_RULES:
            log.warning("config.json: unknown setting %r is ignored", name)
    if values["club_contact"]:
        values["club_contact"] = normalise_email(values["club_contact"])
    return values


def load_settings(env, log):
    port_text = env.get("PORT", "8000")
    try:
        port = int(port_text)
        if not 0 < port < 65536:
            raise ValueError
    except ValueError:
        raise ConfigError(f"PORT must be a port number, not {port_text!r}")

    data_dir = env.get("DATA_DIR") or "data"
    try:
        os.makedirs(os.path.join(data_dir, "outbox"), exist_ok=True)
    except OSError as e:
        raise ConfigError(f"DATA_DIR {data_dir!r} cannot be created: {e}")

    organiser_email = env.get("ORGANISER_EMAIL", "")
    if organiser_email:
        organiser_email = normalise_email(organiser_email)
        if not looks_like_email(organiser_email):
            raise ConfigError(f"ORGANISER_EMAIL is not an email address: {env['ORGANISER_EMAIL']!r}")

    auth = env.get("AUTH", "link") or "link"
    if auth not in ("link", "header"):
        raise ConfigError(f"AUTH must be 'link' or 'header', not {auth!r}")

    import_file = env.get("IMPORT_FILE", "")
    if import_file and not os.path.isfile(import_file):
        raise ConfigError(f"IMPORT_FILE {import_file!r} does not exist")

    rules = load_club_rules(data_dir, log)
    return Settings(
        port=port,
        data_dir=data_dir,
        organiser_email=organiser_email,
        auth=auth,
        mail_sender=env.get("MAIL_SENDER", ""),
        import_file=import_file,
        **rules,
    )
