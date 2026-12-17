"""The current time, and how times are written.

Times are always timezone-aware UTC datetimes in the code, and fixed-width
"YYYY-MM-DDTHH:MM:SSZ" strings in the database (so they sort as text).
"""

import logging
import os
from datetime import datetime, timezone

log = logging.getLogger(__name__)

# Built by hand rather than with strftime so the server's locale cannot change them.
_DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun",
           "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def parse_time(text):
    """Parse an ISO 8601 time into UTC. A time with no offset is taken as UTC.

    Raises ValueError if `text` is not a time.
    """
    if not isinstance(text, str):
        raise ValueError("not a time")
    text = text.strip()
    if "T" not in text:
        raise ValueError("a time needs both a date and a time of day")
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    moment = datetime.fromisoformat(text)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    try:
        return moment.astimezone(timezone.utc)
    except OverflowError:
        raise ValueError("time out of range") from None


def iso(moment):
    """The stored and JSON form of a time."""
    moment = moment.astimezone(timezone.utc)
    return (f"{moment.year:04d}-{moment.month:02d}-{moment.day:02d}T"
            f"{moment.hour:02d}:{moment.minute:02d}:{moment.second:02d}Z")


def format_local(moment, zone):
    """A time as people read it: club time, 24-hour, e.g. 'Sat 1 May 2027, 09:00'."""
    local = moment.astimezone(zone)
    return (f"{_DAYS[local.weekday()]} {local.day} {_MONTHS[local.month - 1]} "
            f"{local.year}, {local.hour:02d}:{local.minute:02d}")


class Clock:
    """Reads DATA_DIR/now.txt afresh on every call; real time if there is none."""

    def __init__(self, data_dir):
        self._path = os.path.join(data_dir, "now.txt")
        self._last_good = None

    def now(self):
        try:
            with open(self._path, encoding="utf-8") as handle:
                moment = parse_time(handle.read())
        except FileNotFoundError:
            self._last_good = None
            return datetime.now(timezone.utc)
        except (OSError, ValueError) as error:
            # Most likely caught mid-rewrite. Jumping to real time could fire
            # timed work early, so stay where the file last said we were.
            log.warning("could not read %s: %s", self._path, error)
            return self._last_good or datetime.now(timezone.utc)
        self._last_good = moment
        return moment
