"""Settings the committee can change, read from DATA_DIR/config.json at start-up."""

import json
import logging
import os
from zoneinfo import ZoneInfo

log = logging.getLogger(__name__)

DEFAULTS = {
    "late_window_hours": 24,
    "reminder_days": 2,
    "reminder_hour": 9,
    "guests_per_member": 1,
    "login_link_days": 7,
    "session_days": 90,
    "login_links_per_hour": 3,
    "timezone": "Europe/London",
    "club_contact": None,
    "mail_sender": "outbox",
}

# Allowed range for each number.
LIMITS = {
    "late_window_hours": (0, 24 * 365),
    "reminder_days": (0, 365),
    "reminder_hour": (0, 23),
    "guests_per_member": (0, 20),
    "login_link_days": (1, 365),
    "session_days": (1, 3650),
    "login_links_per_hour": (1, 1000),
}


class Config:
    def __init__(self, values):
        unknown = set(values) - set(DEFAULTS)
        if unknown:
            log.warning("Unknown settings ignored: %s", ", ".join(sorted(unknown)))
        merged = dict(DEFAULTS)
        merged.update({k: v for k, v in values.items() if k in DEFAULTS})
        for key, (low, high) in LIMITS.items():
            value = merged[key]
            if type(value) is not int or not low <= value <= high:
                raise ValueError(f"config: {key} must be a whole number from {low} to {high}")
        contact = merged["club_contact"]
        if contact is not None and not (isinstance(contact, str) and "@" in contact):
            raise ValueError("config: club_contact must be an email address or null")
        for key, value in merged.items():
            setattr(self, key, value)
        try:
            self.tz = ZoneInfo(self.timezone)
        except Exception:
            raise ValueError(f"config: unknown timezone {self.timezone!r}")

    @classmethod
    def load(cls, data_dir):
        """Read config.json, writing one with the defaults if there is none yet."""
        path = os.path.join(data_dir, "config.json")
        try:
            with open(path, encoding="utf-8-sig") as f:
                values = json.load(f)
        except FileNotFoundError:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(DEFAULTS, f, indent=2)
                f.write("\n")
            values = {}
        except ValueError as e:
            raise ValueError(f"{path} is not valid JSON: {e}")
        if not isinstance(values, dict):
            raise ValueError(f"{path} must contain a JSON object")
        return cls(values)
