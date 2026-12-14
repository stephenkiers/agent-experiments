"""The current time (which tests move using DATA_DIR/now.txt) and time formatting."""

from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Optional
from zoneinfo import ZoneInfo

from .errors import ClockError

# A complete time as the tests write it: 2027-05-01T08:00:00Z
_FULL_TIME_LENGTH = 20


def parse(text: str) -> datetime:
    """An ISO 8601 time with a zone, as an aware UTC datetime. Raises ValueError."""
    text = text.strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"  # Python before 3.11 does not read "Z"
    moment = datetime.fromisoformat(text)
    if moment.tzinfo is None:
        raise ValueError("time has no time zone")
    return moment.astimezone(timezone.utc)


def iso(moment: datetime) -> str:
    """Fixed-width UTC text, so stored times also sort correctly as strings."""
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def local_text(moment: datetime, zone_name: str) -> str:
    """How times are shown to people, e.g. 'Saturday 1 May 2027 at 09:00'."""
    local = moment.astimezone(ZoneInfo(zone_name))
    return f"{local:%A} {local.day} {local:%B %Y} at {local:%H:%M}"


class Clock:
    def __init__(self, data_dir: str) -> None:
        self.path = os.path.join(data_dir, "now.txt")
        self._last_override: Optional[datetime] = None

    def now(self) -> datetime:
        """The time in now.txt, or the real time if there is no such file.

        One deliberate fallback: a file shorter than a full time was probably
        caught half-way through being rewritten, so the previous time is used.
        Raises ClockError for anything else unreadable, and OSError.
        """
        try:
            with open(self.path, encoding="utf-8") as f:
                text = f.read()
        except FileNotFoundError:
            self._last_override = None
            return datetime.now(timezone.utc)
        try:
            self._last_override = parse(text)
        except ValueError as error:
            if self._last_override is None or len(text.strip()) >= _FULL_TIME_LENGTH:
                raise ClockError(f"{self.path} does not hold a time: {error}") from error
        return self._last_override
