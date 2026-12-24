"""How a trip looks to whoever asks.

- Everyone sees the trip and their own place (`me`).
- A member with a place also sees who else is going, as "Mary O.".
- Organisers see everyone going and waiting, with phone numbers and guests.
"""

from __future__ import annotations

from .cabin_records import Hut
from .clock import write_time
from .membership import member_zone
from .places import GOING, TripPlaces
from .records import Booking, ClubRecord, Member, Trip
from .timed_work import reminder_time


def trip_summary(trip: Trip, viewer: Member, places: TripPlaces) -> dict:
    closes_at = places.signup_closes_at(trip, viewer)
    return {
        "id": trip.id,
        "title": trip.title,
        "starts_at": write_time(trip.starts_at),
        "places": trip.places,
        "places_taken": trip.places_taken(),
        "cancelled": trip.cancelled,
        "contacts": list(trip.contacts),
        "meeting_point": trip.meeting_point,
        "reserve_limit": trip.reserve_limit,
        "signup_closes_at": None if closes_at is None else write_time(closes_at),
        "me": places.standing(trip, viewer.id),
    }


def my_trip(trip: Trip, viewer: Member, places: TripPlaces) -> dict:
    """One line of the viewer's own trips; only for a trip they have a booking on."""
    status = places.standing(trip, viewer.id)["status"]
    line = {
        "id": trip.id,
        "title": trip.title,
        "starts_at": write_time(trip.starts_at),
        "date": _start_date(trip, viewer, places),
        "meeting_point": trip.meeting_point,
        "status": status,
        "room": own_room(places.record, trip, viewer)["room"],
    }
    if status != GOING:
        line["position"] = trip.waiting_position(viewer.id)  # an offer does not take them off the list
    return line


def _start_date(trip: Trip, viewer: Member, places: TripPlaces) -> str:
    """The day the trip starts on the viewer's calendar (their zone, else the club's)."""
    try:
        return trip.starts_at.astimezone(member_zone(viewer, places.settings.zone)).date().isoformat()
    except OverflowError:  # the last hours of year 9999 have no local date, so keep the UTC one
        return trip.starts_at.date().isoformat()


def own_room(record: ClubRecord, trip: Trip, viewer: Member) -> dict:
    """The viewer's room and who shares it, as `GET /trips/{id}/cabins` lets them see it: a held plan is
    hidden from members, and organisers, who see it anyway, see full names."""
    hut = trip.hut or Hut()
    if hut.held and not viewer.organiser:
        return {"room": None, "mates": []}
    order = {booking.member_id: place for place, booking in enumerate(trip.going)}
    room, mates = room_and_mates(hut, order, viewer.id)
    people = [record.member(m) for m in mates]
    return {"room": room, "mates": [{"name": p.name if viewer.organiser else p.short_name} for p in people]}


def room_and_mates(hut: Hut, order: dict[int, int], member_id: int) -> tuple[str | None, list[int]]:
    room = hut.assigned.get(member_id)
    return room, [m for m in hut.occupants(room, order) if m != member_id] if room else []


def trip_in_full(trip: Trip, viewer: Member, places: TripPlaces) -> dict:
    view = trip_summary(trip, viewer, places)
    record = places.record
    if viewer.organiser:
        view["going"] = [_going_line(trip, places, booking) for booking in trip.going]
        view["waiting"] = [_organiser_line(record, booking) for booking in trip.waiting]
        return view
    elif trip.is_going(viewer.id):
        view["going"] = [{"name": _member(record, booking).short_name} for booking in trip.going]
    return view


def _going_line(trip: Trip, places: TripPlaces, booking: Booking) -> dict:
    line = _organiser_line(places.record, booking)
    line["reminder_at"] = write_time(reminder_time(trip, places, places.record.member(booking.member_id)))
    return line


def _organiser_line(record: ClubRecord, booking: Booking) -> dict:
    member = _member(record, booking)
    return {"member_id": member.id, "name": member.name, "phone": member.phone,
            "guest_name": booking.guest_name, "guest_diet": booking.guest_diet,
            "guest_allergies": list(booking.guest_allergies)}


def _member(record: ClubRecord, booking: Booking) -> Member:
    return record.member(booking.member_id) or Member(booking.member_id, "", "Former member", "", False, False)
