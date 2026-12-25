"""Time: the club's clock (which the tests move through `now.txt`) and how times are written."""

from __future__ import annotations

import threading
from datetime import datetime, timedelta, timezone, tzinfo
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


def club_time_text(moment: datetime, zone: tzinfo) -> str:
    """A time as a member reads it in a mail: 'Saturday 1 May 2027 at 09:00' in the club's zone."""
    local = moment.astimezone(zone)
    return f"{local:%A} {local.day} {local:%B %Y} at {local:%H:%M}"


def member_zone(member, club_zone: tzinfo) -> tzinfo:
    """The zone a member's calendar is in: their own, or else the club's."""
    from zoneinfo import ZoneInfo
    name = getattr(member, "timezone", None)
    return ZoneInfo(name) if name else club_zone


def local_date(moment: datetime, member, club_zone: tzinfo):
    """The date on the calendar where the member is."""
    return moment.astimezone(member_zone(member, club_zone)).date()


def trip_zone(trip, fallback: tzinfo) -> tzinfo:
    """The trip's own zone if it has one, else the fallback."""
    from zoneinfo import ZoneInfo
    name = getattr(trip, "timezone", None)
    return ZoneInfo(name) if name else fallback


def trip_date(trip, member, club_zone: tzinfo):
    """The date the trip starts: where the trip is if it has a zone, else where the member is."""
    return trip.starts_at.astimezone(trip_zone(trip, member_zone(member, club_zone))).date()


def trip_date_in(trip, zone: tzinfo):
    """The date the trip starts: where the trip is if it has a zone, else in `zone`."""
    return trip.starts_at.astimezone(trip_zone(trip, zone)).date()


def trip_time_text(trip, moment: datetime, zone: tzinfo, label: str = "") -> tuple[str, str]:
    """A moment of the trip (its start, or a car leaving) as a mail writes it: by the trip's clock and
    its zone in brackets, or else in `zone` with the reader's own `label`."""
    if getattr(trip, "timezone", None):
        return club_time_text(moment, trip_zone(trip, zone)), f" ({trip.timezone})"
    return club_time_text(moment, zone), label


def last_day(trip, member, club_zone: tzinfo) -> str:
    """The date of the trip's last day as the member's calendar has it, YYYY-MM-DD."""
    return (trip_date(trip, member, club_zone) + timedelta(days=trip.days - 1)).isoformat()


def local_start(trip, member, club_zone: tzinfo) -> str:
    """`2027-05-03 09:00`: the start by the trip's clock, or else the member's."""
    return trip.starts_at.astimezone(trip_zone(trip, member_zone(member, club_zone))).strftime("%Y-%m-%d %H:%M")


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
