"""The current time, and converting times to and from text.

All times are stored and compared in UTC. Club local time is only used for
what people read, and for working out when "09:00" is.
"""
from __future__ import annotations

import datetime as dt
import os
import time

from .errors import ClockError
from .limits import CLOCK_READ_ATTEMPTS, CLOCK_RETRY_SECONDS

UTC = dt.timezone.utc


def parse(text: str) -> dt.datetime:
    """Read an ISO 8601 time that says which zone it is in.

    Raises ValueError (or OverflowError) if it is not one.
    """
    text = text.strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    moment = dt.datetime.fromisoformat(text)
    if moment.tzinfo is None:
        raise ValueError("time has no zone")
    return moment.astimezone(UTC).replace(microsecond=0)


def iso(moment: dt.datetime) -> str:
    """The stored form. It sorts correctly as text."""
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def local_short(moment: dt.datetime, zone: dt.tzinfo) -> str:
    return moment.astimezone(zone).strftime("%Y-%m-%d %H:%M")


def local_long(moment: dt.datetime, zone: dt.tzinfo) -> str:
    local = moment.astimezone(zone)
    return f"{local:%A} {local.day} {local:%B %Y} at {local:%H:%M}"


class Clock:
    """Real time, unless DATA_DIR/now.txt says otherwise."""

    def __init__(self, data_dir: str) -> None:
        self._path = os.path.join(data_dir, "now.txt")

    def now(self) -> dt.datetime:
        """The current time.

        Raises ClockError if now.txt exists but cannot be read as a time:
        guessing could send reminders or close trips at the wrong moment.
        """
        problem: Exception | None = None
        for _ in range(CLOCK_READ_ATTEMPTS):
            try:
                with open(self._path, encoding="utf-8") as handle:
                    return parse(handle.read())
            except FileNotFoundError:
                return dt.datetime.now(UTC).replace(microsecond=0)
            except (OSError, ValueError, OverflowError) as error:
                problem = error
                time.sleep(CLOCK_RETRY_SECONDS)
        raise ClockError(f"{self._path} does not give a time: {problem}")
