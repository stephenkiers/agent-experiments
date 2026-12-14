"""Signing up, dropping out and accepting an offered place."""

import json

from . import fields, members, places, timers, trips
from .errors import Refused

STARTED = "Sorry, that trip has already started."
CANCELLED = "Sorry, that trip has been cancelled."
GONE = "Sorry, that place has gone."


def _subject(service, actor, body):
    """Whose booking this is about: the caller's, or for organisers anyone's."""
    member_id = body.get("member_id")
    if member_id is None or (type(member_id) is int and member_id == actor["id"]):
        return actor
    if not actor["organiser"]:
        raise Refused(403, "Only an organiser can do that for another member.")
    return members.find(service, member_id)


def _booking(service, trip_id, member_id):
    return service.db.one("SELECT * FROM bookings WHERE trip_id = ? AND member_id = ?",
                          trip_id, member_id)


def _require_open(trip, now):
    if trip["cancelled"]:
        raise Refused(409, CANCELLED)
    if now >= trip["starts_at"]:
        raise Refused(409, STARTED)


def position(service, trip_id, booking):
    """Place in the waiting list, counting from 1."""
    waiting = places.bookings(service.db, trip_id, "waiting")
    return [b["id"] for b in waiting].index(booking["id"]) + 1


def state(service, trip_id, member_id):
    booking = _booking(service, trip_id, member_id)
    if booking is None:
        return {"status": "none"}
    if booking["status"] == "going":
        return {"status": "going"}
    return {"status": "waiting", "position": position(service, trip_id, booking)}


def signup(service, actor, trip_id, body, now):
    """Sign up, or add a guest to an existing booking. Repeating it changes nothing."""
    member = _subject(service, actor, body)
    trip = trips.find(service, trip_id)
    guest = fields.text(body, "guest_name", "guest's name", required=False, limit=100)
    booking = _booking(service, trip_id, member["id"])
    guests = json.loads(booking["guests"]) if booking else []
    new_guest = guest and guest.casefold() not in (g.casefold() for g in guests)

    if booking and not new_guest:
        return state(service, trip_id, member["id"])
    _require_open(trip, now)
    if new_guest and len(guests) >= service.config.guest_limit:
        if service.config.guest_limit == 0:
            raise Refused(409, "Sorry, guests cannot be brought on club trips.")
        raise Refused(409, "Sorry, you cannot bring any more guests on this trip.")

    if booking:
        _add_guest(service, trip, booking, guests + [guest], now)
        booking_id = booking["id"]
    else:
        booking_id = _new_booking(service, trip, member, [guest] if guest else [], now)
    timers.refresh(service, trip_id, now, acting=booking_id)

    result = state(service, trip_id, member["id"])
    if member["id"] != actor["id"]:
        status = ("You have a place." if result["status"] == "going" else
                  f"You are number {result['position']} on the waiting list.")
        service.queue_mail("signed_up_for_you", member, now, trip, status=status)
        service.record(now, actor, "added a guest" if booking else "signed up", member, trip_id)
    return result


def _new_booking(service, trip, member, guests, now):
    others_waiting = places.bookings(service.db, trip["id"], "waiting")
    booking_id = service.db.run(
        "INSERT INTO bookings (trip_id, member_id, guests, status) VALUES (?, ?, ?, 'waiting')",
        trip["id"], member["id"], json.dumps(guests))
    # Outside the late window `settle` hands out places. Inside it nothing moves by
    # itself, so a newcomer takes free places only if nobody is ahead of them.
    if (places.is_late(service, trip, now) and not others_waiting
            and 1 + len(guests) <= places.free_places(service.db, trip)):
        places.give_place(service.db, _booking(service, trip["id"], member["id"]))
    return booking_id


def _add_guest(service, trip, booking, guests, now):
    """A guest never waits alone, so adding one needs the trip not to be full."""
    free = places.free_places(service.db, trip)
    if free <= 0:
        raise Refused(409, "Sorry, the trip is full, so you cannot add a guest.")
    if booking["status"] == "going":
        waiting = places.bookings(service.db, trip["id"], "waiting")
        held = next((places.size(b) - 1 for b in waiting if b["offer"] == "held"), 0)
        on_offer = places.is_late(service, trip, now) and waiting
        if on_offer or free <= held:
            raise Refused(409, "Sorry, the free place is being offered to the waiting list.")
    service.db.run("UPDATE bookings SET guests = ? WHERE id = ?",
                   json.dumps(guests), booking["id"])


def dropout(service, actor, trip_id, body, now):
    """Give up a booking. Dropping out when not on the trip changes nothing."""
    member = _subject(service, actor, body)
    trip = trips.find(service, trip_id)
    booking = _booking(service, trip_id, member["id"])
    if booking is None:
        return {"status": "none"}
    _require_open(trip, now)
    service.db.run("DELETE FROM bookings WHERE id = ?", booking["id"])
    if booking["status"] == "going":
        places.places_freed(service.db, trip_id)
    timers.refresh(service, trip_id, now)
    if member["id"] != actor["id"]:
        service.queue_mail("dropped_for_you", member, now, trip)
        service.record(now, actor, "dropped out", member, trip_id)
    return {"status": "none"}


def accept(service, actor, trip_id, body, now):
    """Take an offered place. A pair offered one place goes without the guest."""
    member = _subject(service, actor, body)
    trip = trips.find(service, trip_id)
    booking = _booking(service, trip_id, member["id"])
    if booking and booking["status"] == "going":
        return {"status": "going"}
    _require_open(trip, now)
    if booking is None or not places.has_offer(service.db, trip, booking, now):
        raise Refused(409, GONE)
    free = places.free_places(service.db, trip)
    places.give_place(service.db, booking, json.loads(booking["guests"])[:free - 1])
    timers.refresh(service, trip_id, now)
    if member["id"] != actor["id"]:
        service.queue_mail("signed_up_for_you", member, now, trip, status="You have a place.")
        service.record(now, actor, "accepted a place", member, trip_id)
    return {"status": "going"}
