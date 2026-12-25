"""Time: the club's clock (which the tests move through `now.txt`) and how times are written."""

from __future__ import annotations

import threading
from datetime import datetime, timezone, tzinfo
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo, available_timezones


def read_time(text: str) -> datetime:
    """Read an ISO 8601 time. A time with no zone is taken as UTC. Raises ValueError."""
    text = text.strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    moment = datetime.fromisoformat(text)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc)


def write_time(moment: datetime) -> str:
    """The way every time leaves the server: UTC, to the second, with a `Z`."""
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def club_time_text(moment: datetime, zone: tzinfo) -> str:
    """A time as a member reads it in a mail: 'Saturday 1 May 2027 at 09:00' in the club's zone."""
    local = moment.astimezone(zone)
    return f"{local:%A} {local.day} {local:%B %Y} at {local:%H:%M}"


@lru_cache(maxsize=None)
def _zone_names() -> frozenset[str]:
    # "localtime" and "Factory" are files some systems ship, not places anyone lives.
    return frozenset(available_timezones()) - {"localtime", "Factory"}


def is_time_zone(name: str) -> bool:
    """Whether this is a time zone name we know, spelt exactly."""
    return name in _zone_names()


def member_zone(name: str | None, club_zone: tzinfo) -> tzinfo:
    """Where a member's calendar is: their own time zone, or else the club's."""
    return ZoneInfo(name) if name else club_zone


class Clock:
    """Real time, unless `DATA_DIR/now.txt` holds a time, which is read afresh on every call."""

    def __init__(self, data_dir: Path):
        self._now_file = data_dir / "now.txt"
        self._last_good: datetime | None = None
        self._guard = threading.Lock()

    def now(self) -> datetime:
        try:
            text = self._now_file.read_text()
        except OSError:
            return datetime.now(timezone.utc)
        try:
            moment = read_time(text)
        except ValueError:
            # The file is being rewritten; keep the last time we could read.
            with self._guard:
                return self._last_good or datetime.now(timezone.utc)
        with self._guard:
            self._last_good = moment
        return moment
