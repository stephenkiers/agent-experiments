"""Places and the waiting list.

A booking is one member plus, optionally, one named guest. It is either wholly
'going' or wholly 'waiting'.

When places come free:
  * before the last `late_window_hours`, waiting bookings are moved up in order,
    skipping any that are too big for what is left;
  * inside that window nobody is moved: everyone waiting is emailed and the
    first to accept gets the place.
"""

from datetime import timedelta

from . import clock, fields, messages
from .errors import Refused


def size(booking):
    return 2 if booking["guest_name"] else 1


def places_taken(unit, trip_id):
    return unit.one(
        "SELECT COALESCE(SUM(1 + (guest_name IS NOT NULL)), 0) FROM bookings "
        "WHERE trip_id = ? AND status = 'going'",
        trip_id,
    )[0]


def in_status(unit, trip_id, status):
    """Bookings with the member's details, oldest first (the waiting list order)."""
    return unit.all(
        "SELECT b.*, m.name, m.phone, m.email FROM bookings b "
        "JOIN members m ON m.id = b.member_id "
        "WHERE b.trip_id = ? AND b.status = ? ORDER BY b.id",
        trip_id, status,
    )


def get(unit, trip_id, member_id):
    return unit.one(
        "SELECT * FROM bookings WHERE trip_id = ? AND member_id = ?", trip_id, member_id
    )


def position(unit, booking):
    return unit.one(
        "SELECT COUNT(*) FROM bookings WHERE trip_id = ? AND status = 'waiting' AND id <= ?",
        booking["trip_id"], booking["id"],
    )[0]


def status_of(unit, booking):
    if booking["status"] == "going":
        return {"status": "going"}
    return {"status": "waiting", "position": position(unit, booking)}


def _trip(unit, trip_id):
    trip = unit.one("SELECT * FROM trips WHERE id = ?", trip_id)
    if not trip:
        raise Refused("There is no such trip.", 404)
    return trip


def open_trip(unit, trip_id):
    """The trip, if bookings on it can still be changed."""
    trip = _trip(unit, trip_id)
    if trip["cancelled"]:
        raise Refused("This trip has been cancelled.")
    if trip["starts_at"] <= clock.stamp(unit.now):
        raise Refused("This trip has already started.")
    return trip


def free_places(unit, trip):
    """Negative when an organiser has cut the places below the number going."""
    return trip["places"] - places_taken(unit, trip["id"])


def _someone_waiting_fits(unit, trip_id, free):
    return any(size(b) <= free for b in in_status(unit, trip_id, "waiting"))


def _in_late_window(unit, trip):
    remaining = clock.parse(trip["starts_at"]) - unit.now
    return remaining <= timedelta(hours=unit.config.late_window_hours)


def places_may_have_freed(unit, trip_id, free_before):
    """Call after any change that can free a place, with the free count from before it."""
    trip = _trip(unit, trip_id)
    if trip["cancelled"] or trip["starts_at"] <= clock.stamp(unit.now):
        return
    free = free_places(unit, trip)
    if _in_late_window(unit, trip):
        if free > max(free_before, 0):
            for b in in_status(unit, trip_id, "waiting"):
                messages.offer(unit, b, trip, b["guest_name"], free)
        return
    for b in in_status(unit, trip_id, "waiting"):
        if size(b) <= free:
            unit.run("UPDATE bookings SET status = 'going' WHERE id = ?", b["id"])
            free -= size(b)
            messages.promoted(unit, b, trip, b["guest_name"])


def sign_up(unit, trip_id, member, data, by_organiser):
    """Sign up, or (if already booked) add, rename or remove the guest.

    `guest_name` left out leaves the guest alone; null or "" removes them.
    """
    trip = open_trip(unit, trip_id)
    guest = fields.text(data, "guest_name", required=False) or None
    booking = get(unit, trip_id, member["id"])
    if booking:
        if "guest_name" in data and guest != booking["guest_name"]:
            _change_guest(unit, trip, member, booking, guest, by_organiser)
        return status_of(unit, get(unit, trip_id, member["id"]))

    needed = 2 if guest else 1
    free = free_places(unit, trip)
    # Nobody may jump past someone waiting who could use the free places.
    going = needed <= free and not _someone_waiting_fits(unit, trip_id, free)
    unit.run(
        "INSERT INTO bookings (trip_id, member_id, status, guest_name) VALUES (?, ?, ?, ?)",
        trip_id, member["id"], "going" if going else "waiting", guest,
    )
    result = status_of(unit, get(unit, trip_id, member["id"]))
    if going:
        messages.signed_up(unit, member, trip, guest, by_organiser)
    else:
        messages.waiting(
            unit, member, trip, guest, result["position"], by_organiser, free_now=needed <= free
        )
    return result


def _change_guest(unit, trip, member, booking, guest, by_organiser):
    free = free_places(unit, trip)
    if guest and not booking["guest_name"]:
        if free < 1:
            raise Refused("The trip is full, so a guest cannot be added. Your booking is unchanged.")
        if booking["status"] == "going" and _someone_waiting_fits(unit, trip["id"], free):
            raise Refused(
                "The free place is being offered to the waiting list, so a guest cannot "
                "be added. Your booking is unchanged."
            )
    unit.run("UPDATE bookings SET guest_name = ? WHERE id = ?", guest, booking["id"])
    messages.guest_changed(unit, member, trip, guest, by_organiser)
    places_may_have_freed(unit, trip["id"], free)


def accept(unit, trip_id, member):
    """Take a free place from the waiting list (used in the last hours before a trip)."""
    trip = open_trip(unit, trip_id)
    booking = get(unit, trip_id, member["id"])
    if not booking:
        raise Refused("You are not on the waiting list for this trip.")
    if booking["status"] == "waiting":
        if size(booking) > free_places(unit, trip):
            raise Refused("Sorry, there is no free place for your booking. You are still waiting.")
        unit.run("UPDATE bookings SET status = 'going' WHERE id = ?", booking["id"])
        messages.signed_up(unit, member, trip, booking["guest_name"], by_organiser=False)
    return {"status": "going"}


def release(unit, trip_id, member_id):
    """Remove a booking and pass its places on."""
    free = free_places(unit, _trip(unit, trip_id))
    unit.run("DELETE FROM bookings WHERE trip_id = ? AND member_id = ?", trip_id, member_id)
    places_may_have_freed(unit, trip_id, free)


def drop_out(unit, trip_id, member, by_organiser):
    trip = open_trip(unit, trip_id)
    if not get(unit, trip_id, member["id"]):
        raise Refused("There is no booking to drop on this trip.")
    messages.dropped_out(unit, member, trip, by_organiser)
    release(unit, trip_id, member["id"])
