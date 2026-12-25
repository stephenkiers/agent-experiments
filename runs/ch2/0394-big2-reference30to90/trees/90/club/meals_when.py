"""When the answers about a meal close for a member (see the setting `meal_answers_close_day_before`)."""

from __future__ import annotations

from datetime import date, datetime, timezone

from .clock import member_zone
from .meal_records import Meal
from .places import LONG_AGO
from .records import Member
from .settings import ClubSettings


def answer_by(meal: Meal, member: Member, settings: ClubSettings) -> datetime | None:
    """From when this member's own answer is refused: the start of the meal's day where they are."""
    if not settings.meals.answers_close_day_before or meal.date is None:
        return None
    zone = member_zone(member.timezone, settings.zone)
    day = date.fromisoformat(meal.date)
    try:
        start = datetime(day.year, day.month, day.day, tzinfo=zone).astimezone(timezone.utc)
    except OverflowError:  # the first day of the calendar, east of Greenwich
        return LONG_AGO
    return max(start, LONG_AGO)  # earlier years cannot be written with four figures everywhere
