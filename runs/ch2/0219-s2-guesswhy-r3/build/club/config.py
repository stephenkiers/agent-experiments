"""Club settings, read once at start from DATA_DIR/config.json.

Every number the committee might argue about lives here, not in the code. A missing file is created
with the defaults; missing or invalid entries fall back to the default (and are logged).
"""
import json
import logging
import os
from zoneinfo import ZoneInfo

log = logging.getLogger("club")

# name -> (default, kind). kind is "int", "str" or "tz".
SETTINGS = {
    "late_window_hours": (24, "int"),         # last N hours before a trip: no automatic promotion
    "reminder_days": (2, "int"),              # reminder goes this many days before the trip...
    "reminder_hour": (9, "int"),              # ...at this hour (0-23) club time
    "timezone": ("Europe/London", "tz"),      # club time, used in every email
    "club_contact": (None, "str"),            # reply-to when a trip has no contacts left
    "login_link_days": (7, "int"),            # how long an emailed login link works
    "session_days": (90, "int"),              # how long a login lasts
    "login_links_per_hour": (3, "int"),       # per address, members or not
    "mail_retry_minutes": (10, "int"),        # wait between attempts to send a failed email
    "mail_retry_days": (3, "int"),            # stop retrying after this long
    "login_link_base": ("https://club.example/login", "str"),
}


class Config:
    def __init__(self, values, zone):
        self.__dict__.update(values)
        self.zone = zone


def _valid(value, kind):
    if kind == "int":
        return isinstance(value, int) and not isinstance(value, bool) and value >= 0
    if kind == "str":
        return isinstance(value, str)
    if kind == "tz":
        try:
            ZoneInfo(value)
            return True
        except Exception:
            return False
    return False


def load(data_dir, organiser_email):
    path = os.path.join(data_dir, "config.json")
    defaults = {k: d for k, (d, _) in SETTINGS.items()}
    defaults["club_contact"] = organiser_email
    stored = {}
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as f:
                stored = json.load(f)
            if not isinstance(stored, dict):
                raise ValueError("config.json must hold a JSON object")
        except (OSError, ValueError) as exc:
            log.error("config.json unreadable (%s); using defaults", exc)
            stored = {}
    else:
        os.makedirs(data_dir, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(defaults, f, indent=2)
            f.write("\n")

    values = {}
    for name, (_, kind) in SETTINGS.items():
        if name in stored and _valid(stored[name], kind):
            values[name] = stored[name]
        else:
            if name in stored:
                log.error("config.json: bad value for %s; using %r", name, defaults[name])
            values[name] = defaults[name]
    if not 0 <= values["reminder_hour"] <= 23:
        log.error("config.json: reminder_hour must be 0-23; using 9")
        values["reminder_hour"] = 9
    return Config(values, ZoneInfo(values["timezone"]))
