"""Time: the club's clock (which the tests move through `now.txt`) and how times are written."""

from __future__ import annotations

import threading
from datetime import date, datetime, timezone, tzinfo
from pathlib import Path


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


def format_row(moment: datetime, zone: tzinfo) -> str:
    local = moment.astimezone(zone)
    return f"{local:%A} {local.day} {local:%B %Y} at {local:%H:%M}"


def club_date(moment: datetime, zone: tzinfo) -> date:
    """The calendar date in the club's zone; the day a trip is on, for reminders and lists."""
    return moment.astimezone(zone).date()


def club_time_text(moment: datetime, zone: tzinfo) -> str:
    """A time as a member reads it in a mail: 'Saturday 1 May 2027 at 09:00' in the club's zone. All
    times in mails are written here."""
    local = moment.astimezone(zone)
    return f"{club_day_text(club_date(moment, zone))} at {local:%H:%M}"


def club_day_text(day: date) -> str:
    return f"{day:%A} {day.day} {day:%B %Y}"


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
