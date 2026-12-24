"""Time zones: which calendar a member lives by, and times and dates as they read there.

A member's own `timezone` wins; a member with none (and anyone who is not a member, such as the
club contact's address) reads times in the club's zone.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone, tzinfo
from zoneinfo import ZoneInfo


def is_known_zone(name: object) -> bool:
    if not isinstance(name, str) or not name.strip() or name != name.strip():
        return False
    try:
        ZoneInfo(name)
    except Exception:  # not found, a folder, a bad path...
        return False
    return True


def zone_for(member, settings) -> tzinfo:
    name = getattr(member, "timezone", None) if member is not None else None
    return ZoneInfo(name) if name else settings.zone


def local_date(moment: datetime, member, settings) -> date:
    """The calendar date at `moment` where the member is."""
    return moment.astimezone(zone_for(member, settings)).date()


def start_of_day(day: date, member, settings) -> datetime:
    """The moment (UTC) a calendar date begins where the member is."""
    return datetime.combine(day, time(0), tzinfo=zone_for(member, settings)).astimezone(timezone.utc)


def end_of_day(day: date, member, settings) -> datetime:
    """The moment (UTC) a calendar date is over where the member is: midnight at its end. A deadline
    given as a date lasts until this moment."""
    return start_of_day(day + timedelta(days=1), member, settings)


def at_hour(day: date, hour: int, member, settings) -> datetime:
    return datetime.combine(day, time(hour), tzinfo=zone_for(member, settings)).astimezone(timezone.utc)


def time_text(moment: datetime, member, settings) -> str:
    """'Saturday 1 May 2027 at 09:00', followed by '(Asia/Bishkek)' for a member with a zone of
    their own."""
    zone = zone_for(member, settings)
    local = moment.astimezone(zone)
    text = f"{local:%A} {local.day} {local:%B %Y} at {local:%H:%M}"
    own = getattr(member, "timezone", None) if member is not None else None
    return f"{text} ({own})" if own else text


def reminder_moment(starts_at: datetime, member, settings) -> datetime:
    """When the member's reminder for a trip is due: `reminder_days` before the trip's date (as the
    member reads it), at `reminder_hour` o'clock where the member is."""
    day = local_date(starts_at, member, settings) - timedelta(days=settings.reminder_days)
    return at_hour(day, settings.reminder_hour, member, settings)
