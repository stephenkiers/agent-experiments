"""The rules for places and the waiting list.

- A booking is a member plus any guests, and they always move together.
- A freed place goes to the first person waiting whose party fits. Someone whose
  party does not fit is passed over but keeps their spot in the queue.
- In the late window before a trip nobody is moved up automatically: everyone
  waiting is told, and the first to accept gets the place.
- Nobody is ever taken off a trip to make room, so a trip can be over-full.
"""

import json
from datetime import timedelta

from . import clock, history, notices, reminders, validate
from .errors import Refused


def get_trip(tx, trip_id):
    trip = tx.execute("SELECT * FROM trips WHERE id = ?", (trip_id,)).fetchone()
    if trip is None:
        raise Refused(404, "there is no such trip")
    return trip


def has_started(app, trip):
    return app.clock.now() >= clock.parse(trip["starts_at"])


def in_late_window(app, trip):
    window = timedelta(hours=app.config["late_window_hours"])
    return app.clock.now() >= clock.parse(trip["starts_at"]) - window


def guests_of(booking):
    return json.loads(booking["guests"])


def party_size(booking):
    return 1 + len(guests_of(booking))


def booked(tx, trip_id, status):
    """Bookings of one status, in the order people joined, with member details."""
    return tx.execute(
        "SELECT b.*, m.name, m.phone, m.email FROM bookings b"
        " JOIN members m ON m.id = b.member_id"
        " WHERE b.trip_id = ? AND b.status = ? ORDER BY b.queue_number",
        (trip_id, status),
    ).fetchall()


def places_taken(tx, trip_id):
    return sum(party_size(booking) for booking in booked(tx, trip_id, "going"))


def free_places(tx, trip):
    return trip["places"] - places_taken(tx, trip["id"])


def current(tx, trip_id, member_id):
    """The member's live booking on a trip, or None."""
    return tx.execute(
        "SELECT * FROM bookings WHERE trip_id = ? AND member_id = ? AND status != 'out'",
        (trip_id, member_id),
    ).fetchone()


def position(tx, trip_id, member_id):
    queue = [booking["member_id"] for booking in booked(tx, trip_id, "waiting")]
    return queue.index(member_id) + 1


def status_of(tx, trip_id, member_id):
    booking = current(tx, trip_id, member_id)
    if booking["status"] == "going":
        return {"status": "going"}
    return {"status": "waiting", "position": position(tx, trip_id, member_id)}


def _claimed_by_waiting(app, tx, trip):
    """Is a free place being held for someone waiting who could take it?

    Only true in the late window; before that they would already have it.
    """
    free = free_places(tx, trip)
    return any(party_size(b) <= free for b in booked(tx, trip["id"], "waiting"))


def _set_status(tx, trip_id, member_id, status):
    tx.execute("UPDATE bookings SET status = ? WHERE trip_id = ? AND member_id = ?",
               (status, trip_id, member_id))


def settle(app, tx, trip_id, free_before):
    """Pass on free places after a change that may have freed some."""
    trip = get_trip(tx, trip_id)
    if trip["cancelled"] or has_started(app, trip):
        return
    free = free_places(tx, trip)
    waiting = booked(tx, trip_id, "waiting")
    if in_late_window(app, trip):
        if free > max(free_before, 0) and waiting:
            for booking in waiting:
                notices.to_booking(app, tx, "offer", trip, booking["member_id"])
        return
    for booking in waiting:
        if party_size(booking) <= free:
            free -= party_size(booking)
            _set_status(tx, trip_id, booking["member_id"], "going")
            history.record(app, tx, None, "promoted", trip_id, booking["member_id"])
            notices.to_booking(app, tx, "promoted", trip, booking["member_id"])


def _open_trip(app, tx, trip_id):
    """The trip, if sign-ups and drop-outs are still possible."""
    trip = get_trip(tx, trip_id)
    if has_started(app, trip):
        raise Refused(409, "this trip has already started")
    if trip["cancelled"]:
        raise Refused(409, "this trip has been cancelled")
    return trip


def _subject_of(tx, actor, data):
    """Who the request is about: the caller, or member_id when an organiser acts for them."""
    member_id = data.get("member_id")
    if member_id is None or member_id == actor["id"]:
        return actor
    if not actor["organiser"]:
        raise Refused(403, "only an organiser can do that for someone else")
    member = tx.execute("SELECT * FROM members WHERE id = ? AND active = 1",
                        (member_id if type(member_id) is int else None,)).fetchone()
    if member is None:
        raise Refused(404, "there is no such member")
    return member


def _by(actor, member):
    return "An organiser did this for you.\n" if actor["id"] != member["id"] else ""


def sign_up(app, tx, actor, trip_id, data):
    trip = _open_trip(app, tx, trip_id)
    member = _subject_of(tx, actor, data)
    guest = validate.text(data, "guest_name", required=False, limit=100)
    if guest and app.config["max_guests"] == 0:
        raise Refused(409, "guests are not allowed")
    booking = current(tx, trip_id, member["id"])
    if booking is not None:
        if guest and guest not in guests_of(booking):
            _add_guest(app, tx, actor, trip, member, booking, guest)
        return status_of(tx, trip_id, member["id"])  # signing up twice is harmless

    guests = [guest] if guest else []
    size = 1 + len(guests)
    if size > trip["places"]:
        raise Refused(409, "this trip does not have enough places for you and a guest")
    fits = size <= free_places(tx, trip) and not _claimed_by_waiting(app, tx, trip)
    status = "going" if fits else "waiting"
    queue_number = tx.execute(
        "SELECT COALESCE(MAX(queue_number), 0) + 1 FROM bookings").fetchone()[0]
    tx.execute(
        "INSERT INTO bookings (trip_id, member_id, status, queue_number, guests)"
        " VALUES (?, ?, ?, ?, ?) ON CONFLICT (trip_id, member_id) DO UPDATE SET"
        " status = excluded.status, queue_number = excluded.queue_number,"
        " guests = excluded.guests",
        (trip_id, member["id"], status, queue_number, json.dumps(guests)),
    )
    history.record(app, tx, actor, "signed up" if fits else "joined waiting list",
                   trip_id, member["id"], f"guest: {guest}" if guest else "")
    notices.to_booking(app, tx, "signup" if fits else "waiting", trip, member["id"],
                       by=_by(actor, member))
    if not fits and in_late_window(app, trip) and size <= free_places(tx, trip):
        notices.to_booking(app, tx, "offer", trip, member["id"])
    reminders.send_due(app, tx, trip_id)
    return status_of(tx, trip_id, member["id"])


def _add_guest(app, tx, actor, trip, member, booking, guest):
    """Refusing leaves the booking exactly as it was."""
    guests = guests_of(booking) + [guest]
    if len(guests) > app.config["max_guests"]:
        raise Refused(409, "you already have as many guests as are allowed on a trip")
    free = free_places(tx, trip)
    needed = 1 if booking["status"] == "going" else 1 + len(guests)
    if free < needed:
        raise Refused(409, "there is no room for a guest; your booking has not changed")
    if booking["status"] == "going" and _claimed_by_waiting(app, tx, trip):
        raise Refused(409, "the free place is for people waiting; your booking has not changed")
    tx.execute("UPDATE bookings SET guests = ? WHERE trip_id = ? AND member_id = ?",
               (json.dumps(guests), trip["id"], member["id"]))
    history.record(app, tx, actor, "added guest", trip["id"], member["id"], guest)
    kind = "signup" if booking["status"] == "going" else "waiting"
    notices.to_booking(app, tx, kind, trip, member["id"], by=_by(actor, member))
    settle(app, tx, trip["id"], free)


def drop_out(app, tx, actor, trip_id, data):
    """Drop a whole booking or, with {"guest": true}, only the guest."""
    trip = _open_trip(app, tx, trip_id)
    member = _subject_of(tx, actor, data)
    booking = current(tx, trip_id, member["id"])
    if booking is None:
        raise Refused(409, "not signed up for this trip")
    free_before = free_places(tx, trip)
    guest_only = validate.flag(data, "guest")
    if guest_only:
        guests = guests_of(booking)
        if not guests:
            raise Refused(409, "there is no guest to remove")
        name = validate.text(data, "guest_name", required=False) or guests[-1]
        if name not in guests:
            raise Refused(409, "there is no guest of that name")
        guests.remove(name)
        tx.execute("UPDATE bookings SET guests = ? WHERE trip_id = ? AND member_id = ?",
                   (json.dumps(guests), trip_id, member["id"]))
        history.record(app, tx, actor, "removed guest", trip_id, member["id"], name)
        notices.to_booking(app, tx, "guest_removed", trip, member["id"], by=_by(actor, member))
    else:
        _set_status(tx, trip_id, member["id"], "out")
        history.record(app, tx, actor, "dropped out", trip_id, member["id"],
                       f"was {booking['status']}")
        notices.to_booking(app, tx, "dropout", trip, member["id"], by=_by(actor, member))
    if booking["status"] == "going" and in_late_window(app, trip):
        what = "removed a guest from" if guest_only else "dropped out of"
        waiting = len(booked(tx, trip_id, "waiting"))
        notices.to_contacts(app, tx, trip, f"{member['name']} {what} the trip at short notice. "
                                           f"Bookings on the waiting list: {waiting}.")
    settle(app, tx, trip_id, free_before)
    reminders.send_due(app, tx, trip_id)
    return {"status": status_of(tx, trip_id, member["id"])["status"] if guest_only else "out"}


def accept(app, tx, actor, trip_id, data):
    """Take a free place from the waiting list."""
    trip = _open_trip(app, tx, trip_id)
    member = _subject_of(tx, actor, data)
    booking = current(tx, trip_id, member["id"])
    if booking is None:
        raise Refused(409, "not on the waiting list for this trip")
    if booking["status"] == "going":
        return {"status": "going"}
    if party_size(booking) > free_places(tx, trip):
        raise Refused(409, "sorry, there is no longer room; you are still on the waiting list")
    _set_status(tx, trip_id, member["id"], "going")
    history.record(app, tx, actor, "accepted a place", trip_id, member["id"])
    notices.to_booking(app, tx, "signup", trip, member["id"], by=_by(actor, member))
    reminders.send_due(app, tx, trip_id)
    return {"status": "going"}


def remove_from_future_trips(app, tx, actor, member_id):
    """Free the places of a member who is leaving. They are not emailed."""
    rows = tx.execute(
        "SELECT t.* FROM bookings b JOIN trips t ON t.id = b.trip_id"
        " WHERE b.member_id = ? AND b.status != 'out' AND t.starts_at > ?",
        (member_id, clock.iso(app.clock.now())),
    ).fetchall()
    for trip in rows:
        free_before = free_places(tx, trip)
        _set_status(tx, trip["id"], member_id, "out")
        history.record(app, tx, actor, "taken off trip", trip["id"], member_id, "member removed")
        settle(app, tx, trip["id"], free_before)
        reminders.send_due(app, tx, trip["id"])
