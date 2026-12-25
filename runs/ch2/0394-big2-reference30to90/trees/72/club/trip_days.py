"""How many days a trip lasts, on whose calendar, and which trips clash for a member.

A trip's first day is the date it starts on the trip's own calendar if it has a time zone, else the reader's (or else the club's); its
last day is `days - 1` later. Two trips clash for a member when they share a day on that member's
calendar. Only the setting `one_trip_at_a_time` makes a clash matter.
"""

from __future__ import annotations

from datetime import date, tzinfo

from .clock import member_zone
from .records import ClubRecord, Member, Trip
from .refusals import Refusal, bad_request
from .settings import ClubSettings

LONGEST = 30


def read_days(body: dict) -> int:
    """`days` from a request body: a whole number from 1 to 30."""
    value = body["days"]
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= LONGEST:
        raise bad_request(f"The number of days must be a whole number from 1 to {LONGEST}.", "days_bad")
    return value


def first_day(trip: Trip, zone: tzinfo) -> date:
    try:
        return trip.starts_at.astimezone(trip.date_zone(zone)).date()
    except OverflowError:  # the last hours of year 9999 have no local date further east
        return trip.starts_at.date()


def last_day(trip: Trip, zone: tzinfo) -> date:
    first = first_day(trip, zone)
    return date.fromordinal(min(first.toordinal() + trip.days - 1, date.max.toordinal()))


def days_of(trip: Trip, member: Member | None, settings: ClubSettings) -> tuple[int, int]:
    """(first, last) day of the trip on the member's calendar, as day numbers."""
    zone = member_zone(member.timezone if member else None, settings.zone)
    first = first_day(trip, zone).toordinal()
    return first, min(first + trip.days - 1, date.max.toordinal())


def clashing_trip(record: ClubRecord, settings: ClubSettings, member_id: int, trip: Trip,
                  leaving: Trip | None = None) -> Trip | None:
    """A trip the member is going on, not cancelled, that shares a day with `trip`; None if none.

    Only when the club keeps `one_trip_at_a_time`. `leaving` is a trip the member is changing from.
    """
    if not settings.one_trip_at_a_time:
        return None
    member = record.member(member_id)
    first, last = days_of(trip, member, settings)
    for other in sorted(record.trips.values(), key=lambda t: (t.starts_at, t.id)):
        if other.id == trip.id or (leaving is not None and other.id == leaving.id):
            continue
        if other.cancelled or not other.is_going(member_id):
            continue
        other_first, other_last = days_of(other, member, settings)
        if other_first <= last and first <= other_last:
            return other
    return None


def clash_refusal(other: Trip) -> Refusal:
    return Refusal(409, f"You are already going on {other.title} (trip {other.id}) on one of those days, "
                        "so you cannot join this trip as well.", "trip_clash")
