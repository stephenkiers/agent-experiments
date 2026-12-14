"""The current time, and conversions. Times are kept as whole seconds since 1970, UTC."""

import os
import time
from datetime import datetime, timedelta, timezone


def parse(text):
    """Read an ISO 8601 time. One with no offset is taken as UTC."""
    text = text.strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    moment = datetime.fromisoformat(text)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return int(moment.timestamp())


def iso(seconds):
    return datetime.fromtimestamp(seconds, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def for_people(seconds, zone):
    """'Saturday 1 May 2027 at 09:00', in club time."""
    local = datetime.fromtimestamp(seconds, zone)
    return f"{local:%A} {local.day} {local:%B %Y} at {local:%H:%M}"


def reminder_time(starts_at, config):
    """reminder_hour, club time, reminder_days before the day of the trip."""
    day = datetime.fromtimestamp(starts_at, config.zone).date() - timedelta(days=config.reminder_days)
    local = datetime(day.year, day.month, day.day, config.reminder_hour, tzinfo=config.zone)
    return int(local.timestamp())


class Clock:
    """DATA_DIR/now.txt if it exists (read every time), otherwise the system clock."""

    def __init__(self, data_dir):
        self.path = os.path.join(data_dir, "now.txt")
        self._last_read = None

    def now(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                self._last_read = parse(f.read())
        except FileNotFoundError:
            return int(time.time())
        except ValueError:
            # Caught half-way through being rewritten: keep the previous time.
            if self._last_read is None:
                raise
        return self._last_read
