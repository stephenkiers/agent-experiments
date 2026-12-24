"""Time zones: where a member is, which calendar day it is for them, and how a time reads to them.

Everywhere a member's date matters (a date shown to them, "the day before" something, a deadline
given as a date) it is the date on the calendar where that member is: in their own time zone, or
else in the club's. A deadline given as a date lasts until midnight at the end of that date there.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone, tzinfo
from functools import lru_cache
from zoneinfo import ZoneInfo, available_timezones


@lru_cache(maxsize=1)
def _known_names() -> frozenset:
    return frozenset(available_timezones())


def is_zone_name(name: object) -> bool:
    if not isinstance(name, str) or not name:
        return False
    known = _known_names()
    if known:
        return name in known
    try:
        ZoneInfo(name)
    except Exception:
        return False
    return True


def zone_of(member, settings) -> tzinfo:
    """The member's own time zone, else the club's."""
    name = getattr(member, "timezone", None)
    if name and is_zone_name(name):
        return ZoneInfo(name)
    return settings.zone


def date_of(moment: datetime, zone: tzinfo) -> date:
    return moment.astimezone(zone).date()


def start_of_day(day: date, zone: tzinfo) -> datetime:
    """The first moment of a calendar day there, in UTC."""
    return datetime.combine(day, time(0, 0), tzinfo=zone).astimezone(timezone.utc)


def end_of_day(day: date, zone: tzinfo) -> datetime:
    """The moment a calendar day ends there (midnight), in UTC: a deadline 'on' that date runs to here."""
    return start_of_day(day + timedelta(days=1), zone)


def at_hour(day: date, hour: int, zone: tzinfo) -> datetime:
    return datetime.combine(day, time(hour, 0), tzinfo=zone).astimezone(timezone.utc)


def time_text(moment: datetime, member, settings) -> str:
    """'Saturday 1 May 2027 at 09:00', in the club's zone; for a member with a time zone of their own,
    in that zone followed by its name in brackets."""
    name = getattr(member, "timezone", None)
    zone = zone_of(member, settings)
    local = moment.astimezone(zone)
    text = f"{local:%A} {local.day} {local:%B %Y} at {local:%H:%M}"
    if name and is_zone_name(name):
        text += f" ({name})"
    return text
