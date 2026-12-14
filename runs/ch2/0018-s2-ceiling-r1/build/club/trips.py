"""Trips: setting them up, signing up, dropping out and accepting a place.

These change the facts. Moving people up, offers, reminders and alerts follow
from places.settle, which runs after every request.
"""

from . import fields, journal, people, places
from .errors import Refusal

STARTED = "This trip has already started, so it is too late to change who is going."
CANCELLED = "This trip has been cancelled."
GONE = "Sorry, that place has gone."


def get(state, trip_id):
    trip = state["trips"].get(str(trip_id))
    if trip is None:
        raise Refusal(404, "We could not find that trip.")
    return trip


def _check_open(trip, now):
    if trip["cancelled"]:
        raise Refusal(409, CANCELLED)
    if places.has_started(trip, now):
        raise Refusal(409, STARTED)


# Setting trips up (organisers)

def create(app, state, now, actor, body):
    trip = {
        "id": state["next_trip_id"],
        "title": fields.text(body, "title", "a title"),
        "starts_at": fields.when(body, "starts_at", app.config.zone),
        "places": fields.places(body),
        "cancelled": False,
        "contacts": [actor["id"]],
        "bookings": [],
        "was_full": False,
        "alert_checked": False,
    }
    state["trips"][str(trip["id"])] = trip
    state["next_trip_id"] += 1
    journal.record(state, now, actor, "created trip", trip=trip)
    return 201, {"id": trip["id"]}


def _contacts(state, value):
    if not isinstance(value, list):
        raise Refusal(400, "Please give the trip contacts as a list of organisers.")
    chosen = []
    for item in value:
        member = people.get_active(state, fields.member_id(item))
        if not member["organiser"]:
            raise Refusal(400, "Only organisers can be contacts for a trip.")
        if member["id"] not in chosen:
            chosen.append(member["id"])
    return chosen


def change(app, state, now, actor, trip_id, body):
    trip = get(state, trip_id)
    if set(body) - {"title", "starts_at", "places", "contacts"}:
        raise Refusal(400, "Only the title, start, places and contacts of a trip can be changed.")
    if trip["cancelled"]:
        raise Refusal(409, CANCELLED)

    changes = {}
    if "title" in body:
        changes["title"] = fields.text(body, "title", "a title")
    if "starts_at" in body:
        changes["starts_at"] = fields.when(body, "starts_at", app.config.zone)
    if "places" in body:
        changes["places"] = fields.places(body)
    if "contacts" in body:
        changes["contacts"] = _contacts(state, body["contacts"])
    changes = {k: v for k, v in changes.items() if trip[k] != v}
    if not changes:
        return 200, {}

    was_upcoming = not places.has_started(trip, now)
    trip.update(changes)
    if "starts_at" in changes:
        trip["alert_checked"] = False
        if app.config.reminder_at(places.starts_at(trip)) > now:
            for booking in trip["bookings"]:
                booking["reminded"] = False  # they need reminding about the new date
    upcoming = was_upcoming or not places.has_started(trip, now)
    if upcoming and ("title" in changes or "starts_at" in changes):
        _tell_everyone(app, state, trip, "trip_changed")
    journal.record(state, now, actor, "changed trip", trip=trip)
    return 200, {}


def cancel(app, state, now, actor, trip_id):
    trip = get(state, trip_id)
    if trip["cancelled"]:
        return 200, {}
    if places.has_started(trip, now):
        raise Refusal(409, "This trip has already started, so it cannot be cancelled.")
    trip["cancelled"] = True
    for booking in trip["bookings"]:
        booking.update(claim_until=None, offered=False, told_open=False)
    _tell_everyone(app, state, trip, "trip_cancelled")
    journal.record(state, now, actor, "cancelled trip", trip=trip)
    return 200, {}


def _tell_everyone(app, state, trip, kind):
    for booking in trip["bookings"]:
        app.postbox.send(state, kind, people.get(state, booking["member_id"]), trip)


# Taking part (members, or organisers for them)

def _subject(state, actor, body):
    """Whose booking is this about? Only organisers may name someone else."""
    if body.get("member_id") is None:
        return actor
    member_id = fields.member_id(body["member_id"])
    if member_id == actor["id"]:
        return actor
    if not actor["organiser"]:
        raise Refusal(403, "Only organisers can do this for someone else.")
    return people.get_active(state, member_id)


def _standing(trip, booking):
    if booking["status"] == places.GOING:
        return {"status": places.GOING}
    return {"status": places.WAITING,
            "position": places.waiting(trip).index(booking) + 1}


def signup(app, state, now, actor, trip_id, body):
    """Join a trip, or add a guest to a booking. Repeating it changes nothing."""
    trip = get(state, trip_id)
    member = _subject(state, actor, body)
    guest = fields.text(body, "guest_name", "your guest's name", required=False) or None
    booking = places.booking_for(trip, member["id"])

    if booking and (guest is None or guest == booking["guest_name"]):
        return 200, _standing(trip, booking)
    _check_open(trip, now)
    if guest and app.config.guest_limit < 1:
        raise Refusal(409, "Guests cannot be brought on club trips.")

    if booking:
        _add_guest(app, trip, booking, guest, now)
        action = "added a guest"
    else:
        booking = places.new_booking(member["id"], guest)
        jumps_queue = places.is_late(app.config, trip, now) and places.waiting(trip)
        if places.size(booking) <= places.unheld_places(trip) and not jumps_queue:
            places.give_place(booking)
        trip["bookings"].append(booking)
        action = "signed up"

    standing = _standing(trip, booking)
    if member is not actor:
        words = ("You have a place." if booking["status"] == places.GOING
                 else f"You are number {standing['position']} on the waiting list.")
        app.postbox.send(state, "signed_up", member, trip, standing=words)
        journal.record(state, now, actor, action, member=member, trip=trip)
    return 200, standing


def _add_guest(app, trip, booking, guest, now):
    if booking["guest_name"]:
        raise Refusal(409, "Each member can bring only one guest on a trip.")
    queue_first = places.is_late(app.config, trip, now) and places.waiting(trip)
    if booking["status"] != places.GOING or places.unheld_places(trip) < 1 or queue_first:
        raise Refusal(409, "There is no spare place for a guest on this trip.")
    booking["guest_name"] = guest


def dropout(app, state, now, actor, trip_id, body):
    """Leave a trip or its waiting list, taking any guest too."""
    trip = get(state, trip_id)
    member = _subject(state, actor, body)
    booking = places.booking_for(trip, member["id"])
    if booking is None:
        return 200, {"status": "none"}
    _check_open(trip, now)
    trip["bookings"].remove(booking)
    if member is not actor:
        app.postbox.send(state, "dropped_out", member, trip)
        journal.record(state, now, actor, "dropped out", member=member, trip=trip)
    return 200, {"status": "none"}


def accept(app, state, now, actor, trip_id, body):
    """Take an offered place. A pair offered a single place comes without the guest."""
    trip = get(state, trip_id)
    member = _subject(state, actor, body)
    _check_open(trip, now)
    booking = places.booking_for(trip, member["id"])
    if booking and booking["status"] == places.GOING:
        return 200, {"status": places.GOING}
    if (booking is None or places.free_places(trip) < 1
            or not places.is_offered(app.config, trip, booking, now)):
        raise Refusal(409, GONE)

    if places.size(booking) > places.free_places(trip):
        booking["guest_name"] = None
    places.give_place(booking)
    # Move it to the end so that the order of `going` is the order places were taken.
    trip["bookings"].remove(booking)
    trip["bookings"].append(booking)
    if member is not actor:
        app.postbox.send(state, "signed_up", member, trip, standing="You have a place.")
        journal.record(state, now, actor, "accepted a place", member=member, trip=trip)
    return 200, {"status": places.GOING}
