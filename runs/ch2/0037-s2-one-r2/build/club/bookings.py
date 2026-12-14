"""Places, the waiting list and who moves up.

A booking is a member plus at most one named guest, and is never split. While the trip
is more than `late_window_hours` away, free places go straight to the waiting list in
order, skipping bookings too big to fit. Closer than that nobody is moved; those waiting
are told and the first to accept gets the place.
"""
from datetime import timedelta

from . import clock, fields, mail, trips
from .errors import Refused


def size(guest_name):
    return 2 if guest_name else 1


def places_taken(tx, trip_id):
    return tx.one("SELECT COALESCE(SUM(1 + (guest_name IS NOT NULL)), 0) FROM bookings "
                  "WHERE trip_id = ? AND status = 'going'", trip_id)[0]


def free_places(tx, trip):
    """Negative when an organiser has cut the places below the number going."""
    return trip["places"] - places_taken(tx, trip["id"])


def find(tx, trip_id, member_id):
    return tx.one("SELECT * FROM bookings WHERE trip_id = ? AND member_id = ?", trip_id, member_id)


def with_members(tx, trip_id, status):
    """Bookings with the member's details, in queue order."""
    return tx.all(
        "SELECT b.member_id, b.guest_name, m.name, m.phone, m.email FROM bookings b "
        "JOIN members m ON m.id = b.member_id WHERE b.trip_id = ? AND b.status = ? ORDER BY b.id",
        trip_id, status)


def position(tx, booking):
    return tx.one("SELECT COUNT(*) FROM bookings WHERE trip_id = ? AND status = 'waiting' "
                  "AND id <= ?", booking["trip_id"], booking["id"])[0]


def describe(tx, booking):
    result = {"status": booking["status"]}
    if booking["status"] == "waiting":
        result["position"] = position(tx, booking)
    return result


def is_late(tx, trip):
    window = timedelta(hours=tx.config.late_window_hours)
    return tx.now >= clock.parse(trip["starts_at"]) - window


def places_freed(tx, trip):
    """Call after anything that may have made room on a trip."""
    if trip["cancelled"] or trips.has_started(tx, trip):
        return
    free = free_places(tx, trip)
    late = is_late(tx, trip)
    for waiter in with_members(tx, trip["id"], "waiting"):
        needed = size(waiter["guest_name"])
        if needed > free:
            continue
        if late:
            mail.place_offered(tx, waiter, trip)
        else:
            _give_place(tx, trip["id"], waiter["member_id"])
            mail.moved_up(tx, waiter, trip, waiter["guest_name"])
            free -= needed


def _give_place(tx, trip_id, member_id):
    tx.run("UPDATE bookings SET status = 'going' WHERE trip_id = ? AND member_id = ?",
           trip_id, member_id)


def _open_trip(tx, trip_id):
    trip = trips.get(tx, trip_id)
    if trip["cancelled"]:
        raise Refused(409, "this trip has been cancelled")
    if trips.has_started(tx, trip):
        raise Refused(409, "this trip has already started")
    return trip


def _confirm(tx, trip, member, by_organiser):
    booking = find(tx, trip["id"], member["id"])
    result = describe(tx, booking)
    mail.booking(tx, member, trip, booking["status"], booking["guest_name"],
                 position=result.get("position"),
                 can_accept=size(booking["guest_name"]) <= free_places(tx, trip),
                 by_organiser=by_organiser)
    return result


def sign_up(tx, trip_id, member, body, by_organiser):
    """Book a place, or change the guest on an existing booking.

    Without "guest_name" an existing booking is left as it is; an empty or null
    "guest_name" removes the guest.
    """
    trip = _open_trip(tx, trip_id)
    guest = fields.text(body, "guest_name", required=False) or None
    booking = find(tx, trip_id, member["id"])
    if booking:
        if "guest_name" not in body or guest == booking["guest_name"]:
            return describe(tx, booking)
        _change_guest(tx, trip, booking, guest)
    else:
        status = "going" if size(guest) <= free_places(tx, trip) else "waiting"
        tx.run("INSERT INTO bookings (trip_id, member_id, status, guest_name) VALUES (?, ?, ?, ?)",
               trip_id, member["id"], status, guest)
    return _confirm(tx, trip, member, by_organiser)


def _change_guest(tx, trip, booking, guest):
    adding = guest and not booking["guest_name"]
    removing = booking["guest_name"] and not guest
    if adding and free_places(tx, trip) < 1:
        raise Refused(409, "the trip is full, so a guest cannot be added; "
                           "your own booking has not changed")
    tx.run("UPDATE bookings SET guest_name = ? WHERE id = ?", guest, booking["id"])
    # A going booking that loses its guest frees a place. A waiting booking that
    # changes size may now fit (but close to the trip it must still be accepted).
    if (removing and booking["status"] == "going") or (
            booking["status"] == "waiting" and not is_late(tx, trip)):
        places_freed(tx, trip)


def accept(tx, trip_id, member, by_organiser):
    trip = _open_trip(tx, trip_id)
    booking = find(tx, trip_id, member["id"])
    if not booking:
        raise Refused(409, "not on the waiting list for this trip")
    if booking["status"] == "going":
        return describe(tx, booking)
    if size(booking["guest_name"]) > free_places(tx, trip):
        raise Refused(409, "sorry, there is no longer room; you are still on the waiting list")
    _give_place(tx, trip_id, member["id"])
    return _confirm(tx, trip, member, by_organiser)


def drop_out(tx, trip_id, member, by_organiser):
    trip = _open_trip(tx, trip_id)
    booking = find(tx, trip_id, member["id"])
    if not booking:
        raise Refused(409, "not signed up for this trip")
    tx.run("DELETE FROM bookings WHERE id = ?", booking["id"])
    mail.dropped_out(tx, member, trip, by_organiser)
    if booking["status"] == "going":
        places_freed(tx, trip)


def release_all(tx, member_id):
    """Free a removed member's bookings on trips still to come."""
    rows = tx.all(
        "SELECT b.id, b.trip_id, b.status FROM bookings b JOIN trips t ON t.id = b.trip_id "
        "WHERE b.member_id = ? AND t.starts_at > ? AND NOT t.cancelled",
        member_id, clock.to_text(tx.now))
    for row in rows:
        tx.run("DELETE FROM bookings WHERE id = ?", row["id"])
        if row["status"] == "going":
            places_freed(tx, trips.get(tx, row["trip_id"]))
