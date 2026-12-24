"""Where a member is: their own time zone if they have one, else the club's.

Everywhere a member's date matters (a date shown to them, "the day before" something, a deadline
given as a date) it is the date on the calendar where that member is.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, tzinfo
from zoneinfo import ZoneInfo

from .records import Member
from .settings import ClubSettings


def known_zone(name: object) -> ZoneInfo | None:
    """The zone with this name, or None when it is not a name we know."""
    if not isinstance(name, str) or not name.strip() or name != name.strip():
        return None
    try:
        return ZoneInfo(name)
    except Exception:
        return None


def zone_of(member: Member | None, settings: ClubSettings) -> tzinfo:
    if member is not None and member.timezone:
        found = known_zone(member.timezone)
        if found is not None:
            return found
    return settings.zone


def local_date(moment: datetime, zone: tzinfo) -> date:
    return moment.astimezone(zone).date()


def start_of_day(day: date, zone: tzinfo) -> datetime:
    """The first moment of a calendar day where `zone` is."""
    return datetime.combine(day, time(0), tzinfo=zone)


def end_of_day(day: date, zone: tzinfo) -> datetime:
    """Midnight at the end of the day: from this moment the next day has begun."""
    return start_of_day(day + timedelta(days=1), zone)
