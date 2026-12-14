"""The clock and time formatting. Times are stored as UTC text: 2027-05-01T08:00:00Z."""

from __future__ import annotations

import datetime as dt
import os
import time
import zoneinfo

from . import limits
from .errors import ClockError

UTC = dt.timezone.utc


def parse(value: object) -> dt.datetime:
    """Parse an ISO 8601 time that states its zone. Raises ValueError otherwise."""
    if not isinstance(value, str):
        raise ValueError("not a time")
    parsed = dt.datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("time has no zone")
    return parsed.astimezone(UTC)


def iso(value: dt.datetime) -> str:
    """Fixed-width UTC text, so stored times also sort correctly as strings."""
    return value.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def local_short(value: dt.datetime, zone: zoneinfo.ZoneInfo) -> str:
    """'2027-05-01 09:00' in `zone`. `value` must be zone-aware."""
    return value.astimezone(zone).strftime("%Y-%m-%d %H:%M")


def local_long(value: dt.datetime, zone: zoneinfo.ZoneInfo) -> str:
    """'Saturday 1 May 2027 at 09:00' in `zone`. `value` must be zone-aware."""
    local = value.astimezone(zone)
    return f"{local:%A} {local.day} {local:%B %Y} at {local:%H:%M}"


class Clock:
    """The current time, read from DATA_DIR/now.txt when that file exists."""

    def __init__(self, data_dir: str) -> None:
        self.path = os.path.join(data_dir, "now.txt")

    def now(self) -> dt.datetime:
        """Raises ClockError if the file is there but still unreadable after a few tries.

        Trying again covers a file caught half-way through being rewritten.
        """
        for attempt in range(limits.CLOCK_READ_ATTEMPTS):
            if attempt:
                time.sleep(limits.CLOCK_RETRY_SECONDS)
            try:
                with open(self.path, encoding="utf-8") as f:
                    return parse(f.read())
            except FileNotFoundError:
                return dt.datetime.now(UTC)
            except (OSError, ValueError):
                continue
        raise ClockError("now.txt does not hold a time like 2027-05-01T08:00:00Z")
