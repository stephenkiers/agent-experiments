"""Times: the current time (which tests can set), and how times are stored and written.

Everything is held in UTC as "YYYY-MM-DDTHH:MM:SSZ", so stored values sort and
compare correctly as text. Club time is only used for wording and reminders.
"""
import os
from datetime import datetime, time, timedelta, timezone

STORED = "%Y-%m-%dT%H:%M:%SZ"


def parse(text):
    """Read an ISO 8601 time. Raises ValueError. A time without a zone is UTC."""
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


def store(moment):
    return moment.astimezone(timezone.utc).strftime(STORED)


_last_read = {}


def now(data_dir):
    """The current time: DATA_DIR/now.txt if it exists, otherwise the real clock."""
    try:
        with open(os.path.join(data_dir, "now.txt"), encoding="utf-8") as handle:
            _last_read[data_dir] = parse(handle.read())
        return _last_read[data_dir]
    except FileNotFoundError:
        _last_read.pop(data_dir, None)
    except ValueError:  # most likely caught halfway through being rewritten
        if data_dir in _last_read:
            return _last_read[data_dir]
    return datetime.now(timezone.utc).replace(microsecond=0)


def in_words(moment, zone):
    """For example "Saturday 1 May 2027 at 09:00", in club time."""
    local = moment.astimezone(zone)
    return f"{local:%A} {local.day} {local:%B %Y} at {local:%H:%M}"


def reminder_due(starts_at, zone, days_before, hour):
    """reminder_days before the trip's club date, at reminder_hour club time."""
    day = starts_at.astimezone(zone).date() - timedelta(days=days_before)
    return datetime.combine(day, time(hour), tzinfo=zone).astimezone(timezone.utc)
