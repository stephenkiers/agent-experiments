"""Places and the waiting list.

A booking is one member, plus at most one guest, and is "going" or "waiting".
Outside the late window, a free place goes straight to the first waiting booking
that fits. Inside it, nobody is moved automatically: everyone waiting is emailed
and the first to accept gets the place.
"""

from contextlib import contextmanager

from . import emails
from .errors import Refused

KEEP = object()  # "guest_name was not mentioned", as opposed to "remove the guest"


def size(booking):
    return 2 if booking["guest_name"] else 1


def places_taken(tx, trip_id):
    return tx.one(
        "SELECT COALESCE(SUM(1 + (guest_name IS NOT NULL)), 0) FROM bookings "
        "WHERE trip_id = ? AND status = 'going'",
        trip_id,
    )[0]


def queue(tx, trip_id, status):
    """Bookings with that status, in order, each with the member's details."""
    return tx.all(
        "SELECT b.*, m.name, m.email, m.phone FROM bookings b "
        "JOIN members m ON m.id = b.member_id "
        "WHERE b.trip_id = ? AND b.status = ? ORDER BY b.id",
        trip_id, status,
    )


def find(tx, trip_id, member_id):
    return tx.one(
        "SELECT * FROM bookings WHERE trip_id = ? AND member_id = ?", trip_id, member_id
    )


def get_trip(tx, trip_id):
    trip = tx.one("SELECT * FROM trips WHERE id = ?", trip_id)
    if trip is None:
        raise Refused(404, "No such trip.")
    return trip


def _open_trip(tx, trip_id):
    trip = get_trip(tx, trip_id)
    if trip["cancelled"]:
        raise Refused(409, "This trip has been cancelled.")
    if tx.now >= trip["starts_at"]:
        raise Refused(409, "This trip has already started.")
    return trip


def _free(tx, trip):
    """Places nobody holds. Zero, never negative, when the trip is over-full."""
    return max(0, trip["places"] - places_taken(tx, trip["id"]))


def _someone_waiting_fits(tx, trip, free):
    return any(size(b) <= free for b in queue(tx, trip["id"], "waiting"))


def fill(tx, trip_id):
    """Outside the late window, move up everyone waiting who now fits, in order."""
    trip = get_trip(tx, trip_id)
    if trip["cancelled"] or tx.now >= trip["starts_at"]:
        return
    if tx.config.in_late_window(trip["starts_at"], tx.now):
        return
    free = _free(tx, trip)
    for booking in queue(tx, trip_id, "waiting"):
        if size(booking) <= free:  # a pair that does not fit keeps its position
            tx.run("UPDATE bookings SET status = 'going' WHERE id = ?", booking["id"])
            emails.promoted(tx, booking, trip, booking["guest_name"])
            free -= size(booking)


@contextmanager
def freeing_places(tx, trip_id):
    """Wrap any change that might free places, to pass them on to the waiting list."""
    free_before = _free(tx, get_trip(tx, trip_id))
    yield
    trip = get_trip(tx, trip_id)
    if trip["cancelled"] or tx.now >= trip["starts_at"]:
        return
    if not tx.config.in_late_window(trip["starts_at"], tx.now):
        fill(tx, trip_id)
        return
    free = _free(tx, trip)
    if free > free_before:
        for booking in queue(tx, trip_id, "waiting"):
            emails.place_free(tx, booking, trip, free, booking["guest_name"])


def _status(tx, booking):
    if booking["status"] == "going":
        return {"status": "going"}
    ahead = tx.one(
        "SELECT COUNT(*) FROM bookings WHERE trip_id = ? AND status = 'waiting' AND id <= ?",
        booking["trip_id"], booking["id"],
    )[0]
    return {"status": "waiting", "position": ahead}


def describe(tx, trip_id, member_id):
    """The member's own booking as shown by the API, or None."""
    booking = find(tx, trip_id, member_id)
    if booking is None:
        return None
    return {**_status(tx, booking), "guest_name": booking["guest_name"]}


def _check_room_for_guest(trip):
    if trip["places"] < 2:
        raise Refused(409, "This trip has only one place, so there is no room for a guest.")


def sign_up(tx, trip_id, member, guest_name=KEEP, by_organiser=False):
    """Book a place, or change the guest on an existing booking."""
    _open_trip(tx, trip_id)
    fill(tx, trip_id)  # nobody new gets ahead of someone already waiting
    if find(tx, trip_id, member["id"]) is None:
        _new_booking(tx, trip_id, member, None if guest_name is KEEP else guest_name, by_organiser)
    elif guest_name is not KEEP:
        _change_guest(tx, trip_id, member, guest_name, by_organiser)
    return _status(tx, find(tx, trip_id, member["id"]))


def _new_booking(tx, trip_id, member, guest_name, by_organiser):
    trip = get_trip(tx, trip_id)
    if guest_name:
        _check_room_for_guest(trip)
    needed = 2 if guest_name else 1
    free = _free(tx, trip)
    # In the late window a free place may be on offer to the list; newcomers join the back.
    going = needed <= free and not _someone_waiting_fits(tx, trip, free)
    tx.run(
        "INSERT INTO bookings (trip_id, member_id, status, guest_name) VALUES (?, ?, ?, ?)",
        trip_id, member["id"], "going" if going else "waiting", guest_name,
    )
    if going:
        emails.booked(tx, member, trip, guest_name, by_organiser)
        return
    position = _status(tx, find(tx, trip_id, member["id"]))["position"]
    emails.waiting(tx, member, trip, guest_name, position, by_organiser)
    if needed <= free:
        emails.place_free(tx, member, trip, free, guest_name)


def _change_guest(tx, trip_id, member, guest_name, by_organiser):
    trip = get_trip(tx, trip_id)
    booking = find(tx, trip_id, member["id"])
    if guest_name == booking["guest_name"]:
        return
    going = booking["status"] == "going"
    if guest_name and not booking["guest_name"]:
        _check_room_for_guest(trip)
        free = _free(tx, trip)
        if going and free < 1:
            raise Refused(409, "Sorry, the trip is full, so a guest can't be added. "
                               "Your own place is unchanged.")
        if going and _someone_waiting_fits(tx, trip, free):
            raise Refused(409, "Sorry, the free place is being offered to the waiting list, so "
                               "a guest can't be added. Your own place is unchanged.")
    with freeing_places(tx, trip_id):
        tx.run("UPDATE bookings SET guest_name = ? WHERE id = ?", guest_name, booking["id"])
    if going:
        emails.booked(tx, member, trip, guest_name, by_organiser)
    elif find(tx, trip_id, member["id"])["status"] == "waiting":
        position = _status(tx, booking)["position"]
        emails.waiting(tx, member, trip, guest_name, position, by_organiser)
        free = _free(tx, trip)
        if size(booking) > free >= (2 if guest_name else 1):  # only now do they fit
            emails.place_free(tx, member, trip, free, guest_name)


def accept(tx, trip_id, member, by_organiser=False):
    """Take a free place from the waiting list."""
    trip = _open_trip(tx, trip_id)
    booking = find(tx, trip_id, member["id"])
    if booking is None:
        raise Refused(409, "You are not on the waiting list for this trip.")
    if booking["status"] == "waiting":
        if size(booking) > _free(tx, trip):
            raise Refused(409, "Sorry, there is no room for your booking. You are still on the "
                               "waiting list.")
        tx.run("UPDATE bookings SET status = 'going' WHERE id = ?", booking["id"])
        emails.booked(tx, member, trip, booking["guest_name"], by_organiser)
    return {"status": "going"}


def drop_out(tx, trip_id, member, by_organiser=False):
    trip = _open_trip(tx, trip_id)
    booking = find(tx, trip_id, member["id"])
    if booking is None:
        raise Refused(409, "Not signed up for this trip.")
    with freeing_places(tx, trip_id):
        tx.run("DELETE FROM bookings WHERE id = ?", booking["id"])
    emails.dropped_out(tx, member, trip, by_organiser)


def release_all(tx, member_id):
    """Free a removed member's places on trips still to come. They are not emailed."""
    upcoming = tx.all(
        "SELECT b.id, b.trip_id FROM bookings b JOIN trips t ON t.id = b.trip_id "
        "WHERE b.member_id = ? AND t.starts_at > ? AND NOT t.cancelled",
        member_id, tx.now,
    )
    for booking in upcoming:
        with freeing_places(tx, booking["trip_id"]):
            tx.run("DELETE FROM bookings WHERE id = ?", booking["id"])
