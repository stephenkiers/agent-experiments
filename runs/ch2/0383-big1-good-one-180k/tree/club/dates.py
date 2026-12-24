"""Dates as a member lives them: the calendar day where that member is.

A member with a time zone of their own reads dates in it; everyone else in the club's zone
(`timezone` in the settings). Times themselves are instants and stay in UTC inside the club.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, tzinfo
from functools import lru_cache
from zoneinfo import ZoneInfo, available_timezones

from .records import Member
from .settings import ClubSettings


@lru_cache(maxsize=1)
def _known_names() -> frozenset[str]:
    return frozenset(available_timezones())


def known_time_zone(name: object) -> bool:
    """True for a name such as Asia/Bishkek that the system knows."""
    if not isinstance(name, str) or not name or name != name.strip():
        return False
    if name not in _known_names():
        return False
    try:
        ZoneInfo(name)
    except Exception:
        return False
    return True


def zone_for(member: Member | None, settings: ClubSettings) -> tzinfo:
    """The zone a member's dates are in: their own, or else the club's."""
    if member is not None and member.timezone:
        return ZoneInfo(member.timezone)
    return settings.zone


def local_date(moment: datetime, member: Member | None, settings: ClubSettings) -> date:
    """The calendar date of an instant where this member is."""
    return moment.astimezone(zone_for(member, settings)).date()


def start_of_day(day: date, member: Member | None, settings: ClubSettings) -> datetime:
    """The instant a calendar day begins where this member is."""
    return datetime.combine(day, time(0, 0), tzinfo=zone_for(member, settings))


def end_of_day(day: date, member: Member | None, settings: ClubSettings) -> datetime:
    """The instant a calendar day ends (midnight at its end) where this member is."""
    return start_of_day(day + timedelta(days=1), member, settings)
