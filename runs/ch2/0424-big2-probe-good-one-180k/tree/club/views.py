"""How a trip looks to whoever asks.

- Everyone sees the trip and their own place (`me`).
- A member with a place also sees who else is going, as "Mary O.".
- Organisers see everyone going and waiting, with phone numbers and guests.
"""

from __future__ import annotations

from . import enough, gifts, history, kit_desk, questions
from .clock import last_day, local_start, write_time
from .places import TripPlaces
from .timed_work import reminder_time
from .records import Booking, ClubRecord, Member, Trip


def trip_summary(trip: Trip, viewer: Member, places: TripPlaces) -> dict:
    return {
        "id": trip.id,
        "title": trip.title,
        "starts_at": write_time(trip.starts_at),
        "timezone": trip.timezone,
        "away": places.away_entry(trip, viewer.id) is not None,
        "local_start": local_start(trip, viewer, places.settings.zone),
        "places": trip.places,
        "places_taken": trip.places_taken(),
        "places_kept": trip.places_kept,
        "series": trip.series,
        "days": trip.days,
        "last_day": last_day(trip, viewer, places.settings.zone),
        "needs_trips": trip.needs_trips,
        "needs_trips_grade": trip.needs_trips_grade,
        "walks_missing": history.walks_missing(places.record, viewer, trip, places.now),
        "needs_at_least": trip.needs_at_least,
        "decide_by": trip.decide_by,
        "cancel_if_short": trip.cancel_if_short,
        "leader_extra": trip.leader_extra,
        "people_going": trip.people_going(),
        "short_by": enough.short_by(trip),
        "places_free": trip.free_places(),
        "cancelled": trip.cancelled,
        "contacts": list(trip.contacts),
        "meeting_point": trip.meeting_point,
        "reserve_limit": trip.reserve_limit,
        "grade": trip.grade,
        "distance_km": trip.distance_km,
        "kit": kit_desk.entries(trip),
        "questions": questions.view(trip),
        "answers_by": trip.answers_by,
        "deposit_pence": trip.deposit_pence,
        "deposit_by": trip.deposit_by,
        "leader_id": trip.leader_id,
        "leader_name": leader_name(places.record, trip, viewer),
        "me": places.standing(trip, viewer.id),
        "signup_closes_at": _closes(places.signup_closes_at(trip, viewer)),
        "budget_pence": trip.budget_pence,
        "opens_on": trip.opens_on,
        "signups_closed": trip.signups_closed,
        "closed_reason": trip.closed_reason if trip.signups_closed else None,
        "signup_opens_at": _closes(places.signup_opens_at(trip, viewer)),
        "watching": viewer.id in trip.watchers,
        "offered_by": gifts.offered_by(places, trip, viewer),
    }


def name_for(viewer: Member, member: Member) -> str:
    """Organisers and the person themselves read the full name; other members the short form."""
    return member.name if viewer.organiser or viewer.id == member.id else member.short_name


def leader_name(record: ClubRecord, trip: Trip, viewer: Member) -> str | None:
    member = record.member(trip.leader_id) if trip.leader_id is not None else None
    return name_for(viewer, member) if member else None


def _closes(moment) -> str | None:
    return write_time(moment) if moment is not None else None


def trip_in_full(trip: Trip, viewer: Member, places: TripPlaces) -> dict:
    view = trip_summary(trip, viewer, places)
    record = places.record
    if viewer.organiser:
        view["going"] = [{**_organiser_line(record, booking),
                          "reminder_at": write_time(reminder_time(trip, places, record.member(booking.member_id)))}
                         for booking in trip.going]
        view["waiting"] = [_organiser_line(record, booking) for booking in trip.waiting]
        return view
    elif trip.is_going(viewer.id):
        view["going"] = [{"name": _member(record, booking).short_name} for booking in trip.going]
    return view


def _organiser_line(record: ClubRecord, booking: Booking) -> dict:
    member = _member(record, booking)
    return {"member_id": member.id, "name": member.name, "phone": member.phone,
            "bed": booking.bed,
            "guest_name": booking.guest_name, "guests": booking.guest_names, "guest_details": booking.guest_details,
            "guest_diet": booking.guest_diet if booking.guest_name else "none",
            "guest_allergies": list(booking.guest_allergies) if booking.guest_name else []}


def _member(record: ClubRecord, booking: Booking) -> Member:
    return record.member(booking.member_id) or Member(booking.member_id, "", "Former member", "", False, False)
