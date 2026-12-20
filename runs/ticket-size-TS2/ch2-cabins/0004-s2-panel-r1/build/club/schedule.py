"""When things fall due, in the club's own time."""

from __future__ import annotations

from datetime import datetime, timedelta

from .settings import ClubSettings


def days_before(starts_at: datetime, days: int, settings: ClubSettings) -> datetime:
    """`days` before the day of `starts_at`, at `reminder_hour`:00 club time."""
    day = starts_at.astimezone(settings.zone).date() - timedelta(days=days)
    local = datetime(day.year, day.month, day.day, settings.reminder_hour, tzinfo=settings.zone)
    return local.astimezone(starts_at.tzinfo)
