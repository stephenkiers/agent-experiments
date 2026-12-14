"""The current time, and the formats we read and write it in.

All times are stored as UTC strings like 2027-05-01T08:00:00Z, which sort in
time order. They are only converted to the club's time zone to be shown.
"""

import os
from datetime import datetime, timezone


def iso(moment):
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse(text):
    """Parse an ISO 8601 time; one with no offset is taken as UTC."""
    if not isinstance(text, str):
        raise ValueError("not a time")
    text = text.strip()
    if text[-1:] in ("Z", "z"):
        text = text[:-1] + "+00:00"
    moment = datetime.fromisoformat(text)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    if not 2000 <= moment.year <= 2200:
        raise ValueError("year out of range")
    return moment.astimezone(timezone.utc).replace(microsecond=0)


class Clock:
    """Real time, unless DATA_DIR/now.txt says otherwise (used by tests)."""

    def __init__(self, data_dir):
        self.path = os.path.join(data_dir, "now.txt")
        self._last_read = None

    def now(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                self._last_read = parse(f.read())
            return self._last_read
        except FileNotFoundError:
            self._last_read = None
        except (OSError, ValueError):
            # Probably caught half-way through being rewritten.
            if self._last_read:
                return self._last_read
        return datetime.now(timezone.utc).replace(microsecond=0)


def local_date_time(moment, tz):
    """'2027-05-01 09:00' in the club's time zone."""
    return moment.astimezone(tz).strftime("%Y-%m-%d %H:%M")


def spoken(moment, tz):
    """'Saturday 1 May 2027 at 09:00' in the club's time zone."""
    local = moment.astimezone(tz)
    return f"{local:%A} {local.day} {local:%B %Y} at {local:%H:%M}"
