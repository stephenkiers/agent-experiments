"""Time: the club's clock (which the tests move through `now.txt`) and how times are written."""

from __future__ import annotations

import threading
from datetime import date, datetime, timedelta, timezone, tzinfo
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


def format_row(moment: datetime, zone: tzinfo) -> str:
    local = moment.astimezone(zone)
    return f"{local:%A} {local.day} {local:%B %Y} at {local:%H:%M}"


def known_zone(name: object) -> bool:
    """Whether `name` is the name of a time zone we know, such as Asia/Bishkek."""
    if not isinstance(name, str) or not name:
        return False
    try:
        ZoneInfo(name)
    except Exception:
        return False
    return name in available_timezones()


def zone_of(member, club_zone: tzinfo) -> tzinfo:
    """The zone a member's dates and times are in: their own, or else the club's."""
    name = getattr(member, "timezone", None)
    return ZoneInfo(name) if name else club_zone


def date_for(member, moment: datetime, club_zone: tzinfo) -> date:
    """The calendar date of `moment` where this member is."""
    return moment.astimezone(zone_of(member, club_zone)).date()


def trip_date(trip, member, club_zone: tzinfo) -> date:
    """The date a trip starts on: where the trip is when it has a time zone of its own, else where this member
    (or, for None, the club) is."""
    name = getattr(trip, "timezone", None)
    if name:
        return trip.starts_at.astimezone(ZoneInfo(name)).date()
    return date_for(member, trip.starts_at, club_zone)


def last_day(trip, member, club_zone: tzinfo) -> str:
    """The date of a trip's last day by this member's calendar, as YYYY-MM-DD."""
    return (trip_date(trip, member, club_zone) + timedelta(days=trip.days - 1)).isoformat()


def local_start(trip, member, club_zone: tzinfo) -> str:
    """When a trip starts, like 2027-05-03 09:00, by the clock in its own time zone or else where the reader is."""
    name = getattr(trip, "timezone", None)
    zone = ZoneInfo(name) if name else zone_of(member, club_zone)
    return trip.starts_at.astimezone(zone).strftime("%Y-%m-%d %H:%M")


def trip_time_text(trip, member, moment: datetime, club_zone: tzinfo) -> str:
    """A time of a trip (its start, or a car leaving for it) as a reader reads it in a mail. A trip with a
    zone of its own is written by the clock there, with the zone in brackets, whoever reads it."""
    name = getattr(trip, "timezone", None) if trip is not None else None
    if name:
        return f"{format_row(moment, ZoneInfo(name))} ({name})"
    return time_for_member(member, moment, club_zone)


def time_for_member(member, moment: datetime, club_zone: tzinfo) -> str:
    """A time as this member reads it in a mail. A member with a zone of their own is told which:
    'Saturday 1 May 2027 at 09:00 (Asia/Bishkek)'."""
    text = format_row(moment, zone_of(member, club_zone))
    name = getattr(member, "timezone", None)
    return f"{text} ({name})" if name else text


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
