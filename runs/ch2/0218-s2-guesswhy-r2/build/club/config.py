"""The committee's numbers: DATA_DIR/config.json, created with defaults and re-read when changed."""
import json
import os
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .store import write_json_atomic

DEFAULTS = {
    "late_window_hours": 24,  # in the last N hours freed places are accepted, not handed out
    "reminder_days": 2,  # reminder goes this many club calendar days before the trip...
    "reminder_hour": 9,  # ...at this hour, club time
    "timezone": "Europe/London",
    "club_contact": None,  # filled in with the first organiser's address
    "guests_per_trip": 1,  # 0 switches guests off; the service supports at most one guest
    "login_url": "https://club.example/login",
    "login_link_days": 7,
    "login_links_per_hour": 3,
    "session_days": 90,
    "mail_retry_minutes": 10,
    "mail_give_up_days": 3,
}


class Config:
    def __init__(self, data_dir, first_organiser_email, log):
        self._path = os.path.join(data_dir, "config.json")
        self._first_email = first_organiser_email
        self._log = log
        self._cache = None
        self._stamp = None
        if not os.path.exists(self._path):
            write_json_atomic(self._path, dict(DEFAULTS, club_contact=first_organiser_email))
        self.zone()  # refuse to start if the time zone is unknown

    def _values(self):
        try:
            stat = os.stat(self._path)
            stamp = (stat.st_mtime_ns, stat.st_size)
            if stamp != self._stamp:
                with open(self._path, encoding="utf-8") as handle:
                    loaded = json.load(handle)
                if not isinstance(loaded, dict):
                    raise ValueError("config.json must hold a JSON object")
                merged = dict(DEFAULTS, club_contact=self._first_email)
                merged.update({k: v for k, v in loaded.items() if v is not None})
                self._cache, self._stamp = merged, stamp
        except (OSError, ValueError) as error:
            self._log("config.json unreadable (%s); using the last good values" % error)
            self._stamp = None
            if self._cache is None:
                self._cache = dict(DEFAULTS, club_contact=self._first_email)
        return self._cache

    def get(self, key):
        return self._values()[key]

    def zone(self):
        name = self.get("timezone")
        try:
            return ZoneInfo(name)
        except (ZoneInfoNotFoundError, ValueError, TypeError, OSError):
            raise SystemExit("Time zone %r is not available on this machine." % (name,))
