"""The committee's settings, from DATA_DIR/config.json.

The file is re-read whenever it changes. A mistake stops the server from
starting; a mistake made while it is running is logged and the last good
settings stay in force.
"""
import json
import logging
import os
import zoneinfo

DEFAULTS = {
    "late_window_hours": 24,
    "claim_hours": 24,
    "reminder_days": 2,
    "reminder_hour": 9,
    "timezone": "Europe/London",
    "club_contact": "",
    "signup_closes_hours": 0,
}
# Allowed range of each whole-number setting.
RANGES = {
    "late_window_hours": (0, 24 * 365),
    "claim_hours": (1, 24 * 365),
    "reminder_days": (0, 365),
    "reminder_hour": (0, 23),
}


class ConfigError(Exception):
    pass


def check(values):
    if not isinstance(values, dict):
        raise ConfigError("the file must hold one JSON object, in { }")
    unknown = sorted(set(values) - set(DEFAULTS))
    if unknown:
        raise ConfigError("unknown setting(s): %s" % ", ".join(unknown))
    merged = {**DEFAULTS, **values}
    for name, (low, high) in RANGES.items():
        value = merged[name]
        if type(value) is not int or not low <= value <= high:
            raise ConfigError("%s must be a whole number from %d to %d" % (name, low, high))
    closes = merged["signup_closes_hours"]
    # JSON allows NaN and Infinity, which are no use as a number of hours.
    if (type(closes) not in (int, float) or not closes >= 0
            or closes == float("inf")):
        raise ConfigError("signup_closes_hours must be a number, 0 or more")
    try:
        zoneinfo.ZoneInfo(merged["timezone"])
    except Exception:
        raise ConfigError("timezone must be a zone name such as Europe/London") from None
    contact = merged["club_contact"]
    if not isinstance(contact, str) or (contact and "@" not in contact):
        raise ConfigError('club_contact must be one email address, or ""')
    return merged


class Config:
    def __init__(self, data_dir):
        self.path = os.path.join(data_dir, "config.json")
        self.seen = None
        self.values = dict(DEFAULTS)
        self.reported = None

    def load(self):
        """Return the current settings; raise ConfigError if the file is wrong."""
        try:
            with open(self.path, "rb") as handle:
                raw = handle.read()
        except FileNotFoundError:
            raw = b"{}"
        except OSError as error:
            raise ConfigError("cannot read %s: %s" % (self.path, error)) from None
        if raw != self.seen:
            try:
                values = check(json.loads(raw.decode("utf-8-sig")))
            except ValueError as error:
                raise ConfigError("not valid JSON: %s" % error) from None
            self.seen, self.values = raw, values
        return self.values

    def current(self):
        try:
            values = self.load()
            self.reported = None
            return values
        except ConfigError as error:
            if str(error) != self.reported:  # Once, not at every tick of the clock.
                self.reported = str(error)
                logging.error("config.json ignored, keeping the previous settings: %s", error)
            return self.values
