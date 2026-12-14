"""Club settings, kept in DATA_DIR/config.json so they can be changed without a programmer.

The file is read each time it is needed, so changes apply without a restart. If
an edit breaks it, the last good settings stay in use and the problem is logged.
"""
import json
import logging
from pathlib import Path
from zoneinfo import ZoneInfo

log = logging.getLogger("club")

DEFAULTS = {
    "timezone": "Europe/London",
    "late_window_hours": 24,
    "reminder_days": 2,
    "reminder_hour": 9,
    "guests_per_trip": 1,
    "login_link_days": 7,
    "login_links_per_hour": 3,
    "session_days": 90,
    "mail_retry_hours": 24,
    "club_contact": "",
}

_RANGES = {
    "late_window_hours": (0, 24 * 30),
    "reminder_days": (0, 365),
    "reminder_hour": (0, 23),
    "guests_per_trip": (0, 20),
    "login_link_days": (1, 365),
    "login_links_per_hour": (1, 1000),
    "session_days": (1, 3650),
    "mail_retry_hours": (0, 24 * 30),
}


def _validate(raw):
    if not isinstance(raw, dict):
        raise ValueError("the file must hold a JSON object")
    unknown = sorted(set(raw) - set(DEFAULTS) - {"MAIL_SENDER"})
    if unknown:
        log.warning("config.json: ignoring unknown settings: %s", ", ".join(unknown))
    settings = {**DEFAULTS, **raw}
    for key, (low, high) in _RANGES.items():
        value = settings[key]
        if type(value) is not int or not low <= value <= high:
            raise ValueError(f"{key} must be a whole number from {low} to {high}")
    try:
        ZoneInfo(settings["timezone"])
    except Exception:
        raise ValueError(f"unknown timezone {settings['timezone']!r}") from None
    if not isinstance(settings["club_contact"], str):
        raise ValueError("club_contact must be an email address or empty")
    return settings


class Config:
    def __init__(self, data_dir):
        self._file = Path(data_dir) / "config.json"
        self._seen = None
        if not self._file.exists():
            self._file.write_text(json.dumps(DEFAULTS, indent=2) + "\n")
        # A broken file at start-up stops the server, so it gets noticed.
        self._seen = self._file.read_bytes()
        self._current = _validate(json.loads(self._seen.decode("utf-8-sig")))

    def get(self):
        try:
            content = self._file.read_bytes()
        except FileNotFoundError:
            content = b"{}"
        except OSError as error:
            log.error("cannot read config.json: %s", error)
            return self._current
        if content != self._seen:
            self._seen = content
            try:
                self._current = _validate(json.loads(content.decode("utf-8-sig")))
            except ValueError as error:
                log.error("config.json not applied, keeping previous settings: %s", error)
        return self._current
