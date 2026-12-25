"""Enough people to go ahead: how short a trip is, and what happens when its deciding day is over."""

from __future__ import annotations

from datetime import datetime, time, timedelta

from . import notices as tell
from .notices import Notice
from .places import TripPlaces
from .records import Trip


def short_by(trip: Trip) -> int | None:
    """How many more people are needed (guests count, those waiting do not); None with no number needed."""
    if trip.needs_at_least is None:
        return None
    return max(0, trip.needs_at_least - trip.people_going())


def day_is_over(places: TripPlaces, trip: Trip) -> bool:
    """The deciding day lasts until midnight at the end of that day in the club's time zone."""
    if trip.decide_by is None:
        return False
    day = datetime.strptime(trip.decide_by, "%Y-%m-%d").date() + timedelta(days=1)
    return places.now >= datetime.combine(day, time(0, 0), tzinfo=places.settings.zone)


def decide_if_short(trip: Trip, places: TripPlaces) -> None:
    """Once per deciding day: a trip that is short tells its contacts and, if asked, is cancelled."""
    if trip.short_decided or trip.needs_at_least is None or trip.decide_by is None:
        return
    if not trip.is_open(places.now) or not day_is_over(places, trip):
        return
    trip.short_decided = True
    if not short_by(trip):
        return
    if trip.cancel_if_short:
        places.cancel(trip)
    places.notices.append(Notice(tell.TOO_FEW, None, trip.id, {
        "going": trip.people_going(), "needed": trip.needs_at_least,
        "cancelled_line": "\nThe trip has been cancelled." if trip.cancel_if_short else ""}))
