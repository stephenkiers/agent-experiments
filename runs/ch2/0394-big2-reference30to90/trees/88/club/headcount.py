"""Enough people to go ahead: a trip may need at least so many going by a day (`decide_by`).

Once that day is over in the club's time zone, a trip that is still open and short tells its
contacts (`too_few`) and, with `cancel_if_short`, is cancelled. That happens once per `decide_by`
(`Trip.headcount_decided`), whether or not the trip was short; another date starts afresh. A trip
cancelled or started when the day ends is looked at again only if it is put back on in time.
"""

from __future__ import annotations

from datetime import date

from . import notices as tell
from .meal_records import read_day
from .notices import Notice
from .places import TripPlaces
from .records import Trip
from .refusals import bad_request


def read_needs_at_least(body: dict) -> int | None:
    """A whole number of 1 or more, or None for null."""
    value = body.get("needs_at_least")
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise bad_request("The number of people needed must be a whole number of 1 or more, or null for none.",
                          "needs_at_least_bad")
    return value


def read_decide_by(body: dict) -> str | None:
    """A real day written YYYY-MM-DD, or None for null."""
    value = body.get("decide_by")
    if value is None:
        return None
    if isinstance(value, str):
        try:
            return read_day(value)
        except ValueError:
            pass
    raise bad_request("The day to decide by must be a real day written like 2027-05-01, or null for none.",
                      "decide_by_bad")


def read_cancel_if_short(body: dict) -> bool:
    value = body.get("cancel_if_short")
    if not isinstance(value, bool):
        raise bad_request("Whether to cancel if short must be true or false.", "cancel_if_short_bad")
    return value


def read_leader_extra(body: dict) -> bool:
    value = body.get("leader_extra")
    if not isinstance(value, bool):
        raise bad_request("Whether the leader takes no place must be true or false.", "leader_extra_bad")
    return value


def short_by(trip: Trip) -> int | None:
    """How many more people are needed; people going count, guests too, those waiting do not."""
    if trip.needs_at_least is None:
        return None
    return max(0, trip.needs_at_least - trip.people_going())


def watch_headcount(trip: Trip, places: TripPlaces) -> None:
    if trip.headcount_decided or trip.needs_at_least is None or trip.decide_by is None:
        return
    if places.now.astimezone(places.settings.zone).date() <= date.fromisoformat(trip.decide_by):
        return
    trip.headcount_decided = True
    going = trip.people_going()
    if going >= trip.needs_at_least:
        return
    cancelling = trip.cancel_if_short
    if cancelling:
        places.cancel(trip)
    places.notices.append(Notice(tell.TOO_FEW, trip_id=trip.id, to_contacts=True, details={
        "going": going, "needed": trip.needs_at_least,
        "cancelled_line": "The trip has been cancelled.\n\n" if cancelling else ""}))
