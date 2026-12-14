"""Time. Everything is stored as whole seconds since 1970 (UTC).

If DATA_DIR/now.txt exists it overrides the real clock.
"""

from __future__ import annotations

import os
import time
from datetime import datetime, timedelta, timezone, tzinfo

from . import limits
from .errors import ClockError


def parse(text: str, zone: tzinfo = timezone.utc) -> int:
    """ISO 8601 to epoch seconds. A time without an offset is a clock time in `zone`;
    one that happens twice means the first.

    Raises ValueError if it isn't a time, or is skipped when the clocks go forward,
    and OverflowError if it is out of range.
    """
    text = text.strip()
    if text[-1:] in ("Z", "z"):
        text = text[:-1] + "+00:00"
    moment = datetime.fromisoformat(text)
    if moment.tzinfo is None:
        local = moment.replace(tzinfo=zone)
        if local.astimezone(timezone.utc).astimezone(zone).replace(tzinfo=None) != moment:
            raise ValueError("that time is skipped when the clocks go forward")
        moment = local
    return int(moment.timestamp())


def iso(seconds: int) -> str:
    """UTC as 2027-05-01T08:00:00Z. Raises OverflowError or ValueError if out of range."""
    return datetime.fromtimestamp(seconds, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def local_short(seconds: int, zone: tzinfo) -> str:
    """'2027-05-01 09:00' in `zone`. Raises OverflowError or ValueError if out of range."""
    return datetime.fromtimestamp(seconds, zone).strftime("%Y-%m-%d %H:%M")


def local_long(seconds: int, zone: tzinfo) -> str:
    """'Saturday 1 May 2027 at 09:00' in `zone`. Raises OverflowError or ValueError if out of range."""
    moment = datetime.fromtimestamp(seconds, zone)
    return f"{moment:%A} {moment.day} {moment:%B %Y} at {moment:%H:%M}"


def local_days_before(seconds: int, days: int, hour: int, zone: tzinfo) -> int:
    """`hour`:00 club time, `days` calendar days before the date of `seconds`."""
    day = datetime.fromtimestamp(seconds, zone).date() - timedelta(days=days)
    return int(datetime(day.year, day.month, day.day, hour, tzinfo=zone).timestamp())


class Clock:
    """The time, which DATA_DIR/now.txt can override. Safe to share between threads."""

    def __init__(self, data_dir: str) -> None:
        self.path = os.path.join(data_dir, "now.txt")

    def now(self) -> int:
        """The current time. now.txt is read afresh and is UTC unless it says otherwise.

        Raises ClockError if the file exists but can't be read as a time, after a few
        tries in case it was caught half-way through being rewritten.
        """
        problem: Exception = ValueError("unreadable")
        for _ in range(limits.CLOCK_READ_ATTEMPTS):
            try:
                with open(self.path, encoding="utf-8") as handle:
                    return parse(handle.read())
            except FileNotFoundError:
                return int(time.time())
            except (OSError, ValueError, OverflowError) as error:
                problem = error
                time.sleep(limits.CLOCK_RETRY_SECONDS)
        raise ClockError(f"now.txt does not hold a time: {problem}")
