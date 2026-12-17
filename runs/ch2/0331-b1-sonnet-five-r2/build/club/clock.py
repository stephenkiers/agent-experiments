"""The current time, and how times are written.

Inside the program every time is an aware UTC datetime. In the database and in
JSON it is "2027-05-01T08:00:00Z" (which sorts correctly as text). Only text for
people to read is in the club's time zone.
"""
import logging
import os
import time
from datetime import datetime, timezone

log = logging.getLogger(__name__)


def to_iso(moment):
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_iso(text):
    """An ISO 8601 time with "Z" or an offset. Raises ValueError otherwise."""
    if not isinstance(text, str):
        raise ValueError("not a time")
    text = text.strip()
    if text[-1:] in ("Z", "z"):
        text = text[:-1] + "+00:00"
    moment = datetime.fromisoformat(text)
    if moment.tzinfo is None:
        raise ValueError("time has no time zone")
    try:
        return moment.astimezone(timezone.utc)
    except OverflowError:
        raise ValueError("time out of range")


def format_local(moment, zone):
    """For people: "Saturday 1 May 2027 at 09:00", in the club's time zone."""
    local = moment.astimezone(zone)
    return f"{local:%A} {local.day} {local:%B %Y} at {local:%H:%M}"


class Clock:
    """now() reads DATA_DIR/now.txt afresh every time, if that file exists."""

    def __init__(self, data_dir):
        self._path = os.path.join(data_dir, "now.txt")
        self._last_read = None

    def now(self):
        # The file may be caught half-written, so a bad read is retried.
        for _ in range(5):
            try:
                with open(self._path, encoding="utf-8") as f:
                    self._last_read = parse_iso(f.read())
                return self._last_read
            except FileNotFoundError:
                return datetime.now(timezone.utc)
            except (OSError, ValueError):
                time.sleep(0.01)
        log.error("now.txt does not hold a valid time")
        return self._last_read or datetime.now(timezone.utc)
