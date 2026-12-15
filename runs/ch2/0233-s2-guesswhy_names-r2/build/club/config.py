"""Committee settings, kept in DATA_DIR/config.json and read afresh whenever needed."""

import json
import logging
import os
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

log = logging.getLogger("club")


class ConfigError(Exception):
    pass


def _whole(minimum, maximum=None):
    def check(value):
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError("must be a whole number")
        if value < minimum or (maximum is not None and value > maximum):
            raise ValueError("must be at least %d" % minimum if maximum is None
                             else "must be between %d and %d" % (minimum, maximum))
        return value
    return check


def _zone(value):
    try:
        ZoneInfo(value)
    except (ZoneInfoNotFoundError, ValueError, TypeError, OSError):
        raise ValueError("must be an IANA time zone name such as Europe/London")
    return value


def _email(value):
    if not isinstance(value, str) or "@" not in value:
        raise ValueError("must be an email address")
    return value.strip()


# key -> (validator, default). A None default means "the first organiser's address".
SETTINGS = {
    "late_window_hours": (_whole(0), 24),
    "reminder_days": (_whole(0), 2),
    "reminder_hour": (_whole(0, 23), 9),
    "timezone": (_zone, "Europe/London"),
    "club_contact": (_email, None),
    "guest_limit": (_whole(0), 1),
    "login_link_days": (_whole(1), 7),
    "session_days": (_whole(1), 90),
    "login_links_per_hour": (_whole(1), 3),
    "mail_retries": (_whole(0), 3),
    "mail_retry_minutes": (_whole(0), 5),
}


class Config:
    def __init__(self, data_dir, organiser_email):
        self.path = os.path.join(data_dir, "config.json")
        self.organiser_email = organiser_email
        self._last_good = None

    def defaults(self):
        return {k: (self.organiser_email if d is None else d) for k, (_, d) in SETTINGS.items()}

    def ensure_file(self):
        """Create config.json with defaults if missing, then validate it (raises ConfigError)."""
        if not os.path.exists(self.path):
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump(self.defaults(), f, indent=2)
                f.write("\n")
        self._last_good = self._read()

    def _read(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                raw = json.load(f)
        except (OSError, ValueError) as exc:
            raise ConfigError("The settings file %s cannot be read: %s." % (self.path, exc))
        if not isinstance(raw, dict):
            raise ConfigError("The settings file %s must contain a JSON object." % self.path)
        values = self.defaults()
        for key, (check, _) in SETTINGS.items():
            if key in raw:
                try:
                    values[key] = check(raw[key])
                except ValueError as exc:
                    raise ConfigError("Setting '%s' in %s %s." % (key, self.path, exc))
        return values

    def get(self):
        """Current settings. A mistake made while running keeps the last good values."""
        try:
            self._last_good = self._read()
        except ConfigError as exc:
            log.error("%s Using the previous settings.", exc)
        return self._last_good
