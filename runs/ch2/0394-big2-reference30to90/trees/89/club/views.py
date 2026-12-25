"""How a trip looks to whoever asks.

- Everyone sees the trip and their own place (`me`).
- A member with a place also sees who else is going, as "Mary O.".
- Organisers see everyone going and waiting, with phone numbers and guests.
"""

from __future__ import annotations

from datetime import date

from .away import is_away
from .cabins import room_shown_to
from .deposit_watch import deposit_missing
from .clock import member_zone, write_time
from .feedback import stars_given
from .headcount import short_by
from .kit import kit_lines
from .places import GOING, TripPlaces
from .records import Booking, ClubRecord, Member, Trip
from .timed_work import reminder_at
from .trip_days import first_day, last_day
from .walks import walks_missing


def trip_summary(trip: Trip, viewer: Member, places: TripPlaces) -> dict:
    closes = places.signups_close_at(trip, viewer)
    opens = places.opens_at(trip, viewer)
    return {
        "id": trip.id,
        "title": trip.title,
        "starts_at": write_time(trip.starts_at),
        "timezone": trip.timezone,
        "local_start": _local_start(trip, viewer, places),
        "days": trip.days,
        "last_day": _last_date(trip, viewer, places).isoformat(),
        "meeting_point": trip.meeting_point,
        "grade": trip.grade,
        "distance_km": trip.distance_km,
        "places": trip.places,
        "places_taken": trip.places_taken(),
        "people_going": trip.people_going(),
        "leader_extra": trip.leader_extra,
        "places_kept": trip.places_kept,
        "places_free": trip.free_places(),
        "reserve_limit": trip.reserve_limit,
        "cancelled": trip.cancelled,
        "signups_closed": trip.signups_closed,
        "closed_reason": trip.closed_reason if trip.signups_closed else None,
        "signup_closes_at": write_time(closes) if closes else None,
        "opens_on": trip.opens_on,
        "signup_opens_at": write_time(opens) if opens else None,
        "watching": viewer.id in trip.watchers,
        "contacts": list(trip.contacts),
        "leader_id": trip.leader_id,
        "leader_name": _leader_name(places.record, trip, viewer),
        "me": places.standing(trip, viewer.id),
        "offered_by": _offered_by(trip, viewer, places),
        "kit": kit_lines(trip),
        "questions": [question.to_dict() for question in trip.questions],
        "answers_by": trip.answers_by,
        "deposit_pence": trip.deposit_pence,
        "budget_pence": trip.budget_pence,
        "deposit_by": trip.deposit_by,
        "needs_at_least": trip.needs_at_least,
        "decide_by": trip.decide_by,
        "cancel_if_short": trip.cancel_if_short,
        "short_by": short_by(trip),
        "series": trip.series_id,
        "needs_trips": trip.needs_trips,
        "needs_trips_grade": trip.needs_trips_grade,
        "walks_missing": walks_missing(places.record, trip, viewer.id, places.now),
        "away": is_away(trip, viewer, places.settings),
    }


def _offered_by(trip: Trip, viewer: Member, places: TripPlaces) -> str | None:
    giver = places.offered_by(trip, viewer.id)
    return giver.shown_name if giver else None  # the giver chose to offer it to this member


def _leader_name(record: ClubRecord, trip: Trip, viewer: Member) -> str | None:
    if trip.leader_id is None:
        return None
    leader = record.member(trip.leader_id)
    return leader.name_seen_by(viewer) if leader else "Former member"


def my_trip(trip: Trip, viewer: Member, places: TripPlaces) -> dict:
    """One line of "my trips": for a trip the viewer has a booking on."""
    status = places.standing(trip, viewer.id)["status"]
    view = {"id": trip.id, "title": trip.title, "starts_at": write_time(trip.starts_at),
            "days": trip.days, "last_day": _last_date(trip, viewer, places).isoformat(),
            "date": _start_date(trip, viewer, places).isoformat(), "room": room_shown_to(trip, viewer),
            "meeting_point": trip.meeting_point, "grade": trip.grade,
            "distance_km": trip.distance_km, "status": status,
            "bed": (trip.booking_of(viewer.id) or Booking(viewer.id)).bed,
            "short_by": short_by(trip),
            "away": is_away(trip, viewer, places.settings),
            "deposit_missing_pence": deposit_missing(places.record, trip, viewer.id)}
    if status != GOING:  # an offered place keeps its place in the queue until it is accepted
        view["position"] = trip.waiting_position(viewer.id)
    return view


def history_entry(trip: Trip, member: Member, organiser_view: Member, places: TripPlaces) -> dict:
    """One walk the member has done (or was marked absent from): dates on the member's own calendar."""
    booking = trip.booking_of(member.id)
    return {"id": trip.id, "title": trip.title, "starts_at": write_time(trip.starts_at),
            "date": _start_date(trip, member, places).isoformat(), "grade": trip.grade,
            "distance_km": trip.distance_km,
            "leader_name": _leader_name(places.record, trip, organiser_view),
            "guest_name": booking.guest_name or None, "guests": [g.name for g in booking.guests],
            "present": booking.present,
            "stars": stars_given(trip, member.id)}


def _local_start(trip: Trip, viewer: Member, places: TripPlaces) -> str:
    """The start as 2027-05-03 09:00 by the trip's own clock, or else the viewer's (or the club's)."""
    zone = trip.date_zone(member_zone(viewer.timezone, places.settings.zone))
    try:
        return f"{trip.starts_at.astimezone(zone):%Y-%m-%d %H:%M}"
    except OverflowError:  # the last hours of year 9999 have no local time further east
        return f"{trip.starts_at:%Y-%m-%d %H:%M}"


def _start_date(trip: Trip, viewer: Member, places: TripPlaces) -> date:
    """The day the trip starts on the viewer's own calendar (or else the club's)."""
    try:
        return first_day(trip, member_zone(viewer.timezone, places.settings.zone))
    except OverflowError:  # the last hours of year 9999 have no local date further east
        return trip.starts_at.date()


def _last_date(trip: Trip, viewer: Member, places: TripPlaces) -> date:
    return last_day(trip, member_zone(viewer.timezone, places.settings.zone))


def trip_in_full(trip: Trip, viewer: Member, places: TripPlaces) -> dict:
    view = trip_summary(trip, viewer, places)
    record = places.record
    if viewer.organiser:
        view["going"] = [{**_organiser_line(record, booking),
                          "reminder_at": write_time(reminder_at(trip, places, booking.member_id))}
                         for booking in trip.going]
        view["waiting"] = [_organiser_line(record, booking) for booking in trip.waiting]
        return view
    elif trip.is_going(viewer.id):
        view["going"] = [{"name": _member(record, booking).short_name} for booking in trip.going]
    return view


def _organiser_line(record: ClubRecord, booking: Booking) -> dict:
    member = _member(record, booking)
    return {"member_id": member.id, "name": member.shown_name, "phone": member.phone,
            "guest_name": booking.guest_name, "guests": [g.name for g in booking.guests],
            "guest_diet": booking.guest_diet, "guest_allergies": list(booking.guest_allergies),
            "guest_details": [{"name": g.name, "diet": g.diet, "allergies": list(g.allergies)}
                              for g in booking.guests],
            "bed": booking.bed}


def _member(record: ClubRecord, booking: Booking) -> Member:
    return record.member(booking.member_id) or Member(booking.member_id, "", "Former member", "", False, False)
