"""The current time, and how times are written.

Times are kept as text like 2027-01-10T12:00:00Z, which sorts in time order.
Calendar dates that matter to people (today, claim numbers, 18:00) are UK ones.
"""
import os
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

UK = ZoneInfo("Europe/London")
_FORMAT = "%Y-%m-%dT%H:%M:%SZ"


def stamp(moment):
    return moment.astimezone(timezone.utc).strftime(_FORMAT)


def parse(text):
    moment = datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def uk_date(moment):
    return moment.astimezone(UK).date()


class Clock:
    """Reads DATA_DIR/now.txt each time if it exists (used by tests)."""

    def __init__(self, data_dir):
        self._path = os.path.join(data_dir, "now.txt")
        self._last_read = None

    def now(self):
        try:
            with open(self._path, encoding="utf-8") as handle:
                text = handle.read()
        except FileNotFoundError:
            return datetime.now(timezone.utc).replace(microsecond=0)
        try:
            if "T" not in text:
                raise ValueError("not a time")
            self._last_read = parse(text).replace(microsecond=0)
        except ValueError:
            # Probably caught half-way through being rewritten.
            if self._last_read is None:
                raise
        return self._last_read
