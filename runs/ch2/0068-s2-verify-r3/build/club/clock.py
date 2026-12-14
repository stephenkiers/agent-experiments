"""Time. Everything is stored as whole seconds since 1970, UTC."""

import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

HOUR = 3600


def parse(text):
    """Turn an ISO 8601 time with a zone ("...Z" or an offset) into seconds."""
    if not isinstance(text, str):
        raise ValueError("not a time")
    moment = datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    if moment.tzinfo is None:
        raise ValueError("time has no zone")
    return int(moment.timestamp())


def iso(seconds):
    return datetime.fromtimestamp(seconds, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def in_words(seconds, zone):
    """For emails, in club time: "Saturday 1 May 2027 at 09:00"."""
    local = datetime.fromtimestamp(seconds, zone)
    return f"{local:%A} {local.day} {local:%B %Y} at {local:%H:%M}"


def reminder_time(starts_at, config):
    """reminder_hour o'clock, club time, reminder_days calendar days before the trip."""
    day = datetime.fromtimestamp(starts_at, config.timezone).date() - timedelta(days=config.reminder_days)
    return int(datetime(day.year, day.month, day.day, config.reminder_hour, tzinfo=config.timezone).timestamp())


class Clock:
    """The real time, unless DATA_DIR/now.txt says otherwise (used for testing)."""

    def __init__(self, data_dir):
        self._file = Path(data_dir) / "now.txt"
        self._last_read = None

    def now(self):
        try:
            text = self._file.read_text(encoding="utf-8")
        except FileNotFoundError:
            return int(time.time())
        try:
            self._last_read = parse(text)
        except ValueError:
            # Probably caught half-way through being rewritten. Never fall back to the
            # real time here: it could send reminders that are not due.
            if self._last_read is None:
                raise
        return self._last_read
