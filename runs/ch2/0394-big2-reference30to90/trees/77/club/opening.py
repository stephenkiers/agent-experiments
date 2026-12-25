"""The day booking opens: when a trip's `opens_on` day begins for a member, and who asked to be told.

The day begins where the member is (their time zone, else the club's), as the closing lines do.
Somebody who asked (`Trip.watchers`) is mailed once when the trip opens for them; a request ends
when they are told, or when they have a booking by then.
"""

from __future__ import annotations


from . import notices as tell
from .meal_records import read_day
from .notices import Notice
from .places import TripPlaces
from .records import Member, Trip
from .refusals import Refusal, bad_request


def read_opens_on(body: dict) -> str | None:
    """`opens_on` from a request body: a real day written YYYY-MM-DD, or None for null."""
    value = body.get("opens_on")
    if value is None:
        return None
    if isinstance(value, str):
        try:
            return read_day(value)
        except ValueError:
            pass
    raise bad_request("The day booking opens must be a real day written like 2027-05-01, or null for none.",
                      "opens_on_bad")


def watch(places: TripPlaces, trip: Trip, member: Member, wanted: bool) -> dict:
    """Ask to be told when the trip opens, or take the request back. Doing either twice changes nothing."""
    if not wanted:
        if member.id in trip.watchers:
            trip.watchers.remove(member.id)
        return {"watching": False}
    if trip.booking_of(member.id) is not None:
        raise Refusal(409, "You have a booking on this trip, so there is nothing to wait for.", "already_booked")
    if trip.cancelled:
        raise Refusal(409, "This trip has been cancelled.", "trip_cancelled")
    if trip.has_started(places.now):
        raise Refusal(409, "This trip has already started.", "trip_started")
    if places.is_open_to(trip, member):
        raise Refusal(409, "This trip is open for sign-ups already.", "already_open")
    if member.id not in trip.watchers:
        trip.watchers.append(member.id)
    return {"watching": True}


def watch_openings(trip: Trip, places: TripPlaces) -> None:
    """Tell those who asked, once the trip is open to them. Only for a trip still on."""
    for member_id in list(trip.watchers):
        member = places.record.member(member_id)
        if member is None or not member.active or trip.booking_of(member_id) is not None:
            trip.watchers.remove(member_id)
        elif places.is_open_to(trip, member):
            trip.watchers.remove(member_id)
            places.notices.append(Notice(tell.SIGNUPS_OPEN, member_id, trip.id))
