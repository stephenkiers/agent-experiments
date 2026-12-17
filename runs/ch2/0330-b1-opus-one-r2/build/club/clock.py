"""The current time, and turning times into text.

If DATA_DIR/now.txt exists, the time written in it is "now". It is read afresh every
time, so the clock can be moved by rewriting the file (the tests do this).
"""

import logging
import os
import time
from datetime import datetime, timezone

log = logging.getLogger(__name__)

DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December"]


def parse_time(value):
    """Parse an ISO 8601 time into an aware UTC datetime. Raises ValueError."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError("not a time")
    text = value.strip()
    if text[-1] in "Zz":
        text = text[:-1] + "+00:00"
    moment = datetime.fromisoformat(text)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc)


def format_time(moment):
    """UTC ISO 8601 to the second, e.g. 2027-05-01T08:00:00Z."""
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def format_local(moment, tz):
    """Club-time text for people, e.g. 'Saturday 1 May 2027 at 09:00'."""
    local = moment.astimezone(tz)
    return (f"{DAYS[local.weekday()]} {local.day} {MONTHS[local.month - 1]} {local.year}"
            f" at {local:%H:%M}")


class Clock:
    def __init__(self, data_dir):
        self.path = os.path.join(data_dir, "now.txt")
        self._last_file_time = None

    def now(self):
        for _attempt in range(5):
            try:
                with open(self.path, encoding="utf-8") as f:
                    text = f.read().strip()
            except FileNotFoundError:
                return datetime.now(timezone.utc)
            try:
                self._last_file_time = parse_time(text)
                return self._last_file_time
            except ValueError:
                # Probably caught half-way through being rewritten; try again shortly.
                time.sleep(0.01)
        if self._last_file_time is not None:
            return self._last_file_time
        log.warning("%s does not hold a valid time; using the real time", self.path)
        return datetime.now(timezone.utc)
