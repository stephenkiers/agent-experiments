"""The current time (which DATA_DIR/now.txt can override) and time formats.

Times are stored as UTC strings in one fixed format, so they sort and compare as text.
"""
from datetime import datetime, time, timedelta, timezone
from pathlib import Path

FORMAT = "%Y-%m-%dT%H:%M:%SZ"


def to_text(moment):
    return moment.astimezone(timezone.utc).strftime(FORMAT)


def parse(text):
    """An ISO 8601 time with a zone (`Z` or an offset) as an aware UTC datetime."""
    if not isinstance(text, str):
        raise ValueError("not a time")
    moment = datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    if moment.tzinfo is None:
        raise ValueError("time has no zone")
    try:
        return moment.astimezone(timezone.utc).replace(microsecond=0)
    except OverflowError:
        raise ValueError("time out of range")


class Clock:
    def __init__(self, data_dir):
        self.path = Path(data_dir) / "now.txt"
        self.last_read = None

    def now(self):
        try:
            self.last_read = parse(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            self.last_read = None
        except ValueError:
            # Probably caught half-way through being rewritten: keep the last value.
            if self.last_read is None:
                raise
        return self.last_read or datetime.now(timezone.utc).replace(microsecond=0)


def club_time(text, tz):
    """How a time is written in emails: club time, 24-hour clock."""
    return parse(text).astimezone(tz).strftime("%A %-d %B %Y at %H:%M")


def reminder_due(starts_at, config):
    start = parse(starts_at)
    day = start.astimezone(config.tz).date() - timedelta(days=config.reminder_days)
    due = datetime.combine(day, time(config.reminder_hour), config.tz)
    if due >= start:  # same-day reminders for a trip that leaves before the reminder hour
        due = datetime.combine(day - timedelta(days=1), time(config.reminder_hour), config.tz)
    return due
