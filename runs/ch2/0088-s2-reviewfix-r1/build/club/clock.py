"""The current time, and conversion to and from the strings the service uses.

Times are held as whole seconds since 1970 (UTC). If DATA_DIR/now.txt exists it
overrides the system clock; it is read every time so that tests can move it.
"""
from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone, tzinfo
from pathlib import Path

from . import limits
from .errors import ClockError


def parse(text: str) -> int:
    """Turn an ISO 8601 string with a zone (e.g. ...Z) into seconds.

    Raises ValueError if it is not one.
    """
    text = text.strip()
    if text[-1:] in ("Z", "z"):
        text = text[:-1] + "+00:00"
    moment = datetime.fromisoformat(text)
    if moment.tzinfo is None:
        raise ValueError("the time needs a zone, for example 2027-05-01T08:00:00Z")
    try:
        return int(moment.timestamp())
    except OverflowError as error:
        raise ValueError("time out of range") from error


def iso(seconds: int) -> str:
    return datetime.fromtimestamp(seconds, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def local(seconds: int, zone: tzinfo) -> str:
    """A time as members read it: club time, 24-hour clock."""
    moment = datetime.fromtimestamp(seconds, zone)
    return f"{moment:%a} {moment.day} {moment:%B %Y} at {moment:%H:%M}"


def reminder_due(starts_at: int, zone: tzinfo, days_before: int, hour: int) -> int:
    """`hour`:00 club time, `days_before` calendar days before the trip's local date."""
    date = datetime.fromtimestamp(starts_at, zone).date() - timedelta(days=days_before)
    due = datetime(date.year, date.month, date.day, hour, tzinfo=zone)
    if due.timestamp() >= starts_at:  # only possible with reminder_days = 0
        due -= timedelta(days=1)
    return int(due.timestamp())


class Clock:
    def __init__(self, data_dir: Path) -> None:
        self.path = data_dir / "now.txt"

    def now(self) -> int:
        """The time in now.txt, or the system time if there is no such file.

        Raises ClockError if the file is there but cannot be read as a time.
        """
        problem: Exception | None = None
        for _ in range(limits.FILE_READ_ATTEMPTS):
            try:
                return parse(self.path.read_text())
            except FileNotFoundError:
                return int(time.time())
            except (OSError, ValueError) as error:
                problem = error
                time.sleep(limits.FILE_READ_PAUSE_SECONDS)  # perhaps being rewritten
        raise ClockError(f"cannot read the time from {self.path}: {problem}")
