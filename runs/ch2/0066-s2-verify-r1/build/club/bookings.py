"""Who gets a place: signing up, guests, dropping out and the waiting list.

A booking is one member plus, optionally, one guest. It is going or waiting as a
whole. The rules, in one place:

* Waiting bookings are served in the order they joined. One too big for the free
  places (a pair, one place) is passed over but keeps its turn.
* Outside the late window, free places are filled automatically.
* Inside it (the last `late_window_hours`) nobody is moved up. Everyone waiting
  is emailed and the first to accept gets the place.
* Nobody new goes ahead of a waiting booking that could use a free place.
* A trip with more people than places (after `places` was reduced) keeps them all.
"""

from datetime import timedelta

from . import clock, notices
from .errors import Refused


def size(booking):
    return 2 if booking["guest_name"] else 1


def starts(trip):
    return clock.parse(trip["starts_at"])


def in_late_window(ctx, trip):
    return ctx.now >= starts(trip) - timedelta(hours=ctx.config.late_window_hours)


def places_taken(ctx, trip_id):
    return ctx.one("SELECT COALESCE(SUM(1 + (guest_name IS NOT NULL)), 0) FROM bookings "
                   "WHERE trip_id = ? AND status = 'going'", trip_id)[0]


def in_status(ctx, trip_id, status):
    """Bookings with the member's details, in queue order."""
    return ctx.all(
        "SELECT b.*, m.name, m.phone, m.email FROM bookings b JOIN members m "
        "ON m.id = b.member_id WHERE b.trip_id = ? AND b.status = ? ORDER BY b.id",
        trip_id, status)


def find(ctx, trip_id, member_id):
    return ctx.one("SELECT * FROM bookings WHERE trip_id = ? AND member_id = ?",
                   trip_id, member_id)


def status_of(ctx, booking):
    """The reply for a booking: going, or waiting with its place in the queue."""
    if booking["status"] == "going":
        return {"status": "going"}
    position = ctx.one("SELECT COUNT(*) FROM bookings WHERE trip_id = ? "
                       "AND status = 'waiting' AND id <= ?", booking["trip_id"], booking["id"])[0]
    return {"status": "waiting", "position": position}


def require_open(ctx, trip):
    if trip["cancelled"]:
        raise Refused(409, "This trip has been cancelled")
    if ctx.now >= starts(trip):
        raise Refused(409, "This trip has already started")


def _could_take(ctx, trip, extra, own_booking_id=None):
    """May `extra` more people have places right now, without jumping the queue?"""
    free = trip["places"] - places_taken(ctx, trip["id"])
    return extra <= free and not any(
        size(w) <= free for w in in_status(ctx, trip["id"], "waiting")
        if w["id"] != own_booking_id)


def fill_places(ctx, trip, newly_freed=True):
    """Deal with free places after something changed. Call with a current trip row.

    `newly_freed` says whether places have opened up, which in the late window is
    what makes us email the waiting list.
    """
    if trip["cancelled"] or ctx.now >= starts(trip):
        return
    free = trip["places"] - places_taken(ctx, trip["id"])
    late = in_late_window(ctx, trip)
    if late and not newly_freed:
        return
    for booking in in_status(ctx, trip["id"], "waiting"):
        if late:
            if free > 0:
                notices.place_offered(ctx, booking, trip, fits=size(booking) <= free)
        elif size(booking) <= free:
            ctx.run("UPDATE bookings SET status = 'going' WHERE id = ?", booking["id"])
            free -= size(booking)
            notices.moved_up(ctx, booking, trip, booking)


def sign_up(ctx, trip, member, data, by_organiser):
    """Make a booking, or change the guest on an existing one."""
    require_open(ctx, trip)
    guest = data.get("guest_name")
    if guest is not None:
        if not isinstance(guest, str) or len(guest.strip()) > 100:
            raise Refused(400, "'guest_name' must be a name of up to 100 characters")
        guest = " ".join(guest.split()) or None

    booking = find(ctx, trip["id"], member["id"])
    if booking:
        if "guest_name" not in data or (guest is None and not booking["guest_name"]):
            raise Refused(409, "Already signed up for this trip")
        return _change_guest(ctx, trip, member, booking, guest, by_organiser)

    status = "going" if _could_take(ctx, trip, 2 if guest else 1) else "waiting"
    ctx.run("INSERT INTO bookings (trip_id, member_id, status, guest_name) VALUES (?, ?, ?, ?)",
            trip["id"], member["id"], status, guest)
    booking = find(ctx, trip["id"], member["id"])
    result = status_of(ctx, booking)
    if status == "going":
        notices.signed_up(ctx, member, trip, booking, by_organiser)
    else:
        notices.waiting(ctx, member, trip, booking, result["position"], by_organiser)
        # Joining late while a place is already on offer: offer it to them too.
        if size(booking) <= trip["places"] - places_taken(ctx, trip["id"]):
            notices.place_offered(ctx, member, trip)
    return result


def _change_guest(ctx, trip, member, booking, guest, by_organiser):
    if guest == booking["guest_name"]:
        return status_of(ctx, booking)
    adding = not booking["guest_name"]
    if adding:
        if booking["status"] == "going":
            allowed = _could_take(ctx, trip, 1)
        else:
            allowed = places_taken(ctx, trip["id"]) < trip["places"]
        if not allowed:
            raise Refused(409, "There is no place free for a guest. "
                               "Your own booking has not changed.")
    ctx.run("UPDATE bookings SET guest_name = ? WHERE id = ?", guest, booking["id"])
    booking = find(ctx, trip["id"], member["id"])
    notices.guest_changed(ctx, member, trip, booking, by_organiser)
    if guest is None:
        # Frees a place, or lets a waiting pair become one person who fits.
        fill_places(ctx, trip, newly_freed=booking["status"] == "going")
    return status_of(ctx, find(ctx, trip["id"], member["id"]))


def accept(ctx, trip, member, by_organiser):
    require_open(ctx, trip)
    booking = find(ctx, trip["id"], member["id"])
    if booking is None:
        raise Refused(409, "Not on the waiting list for this trip")
    if booking["status"] == "going":
        return {"status": "going"}  # accepting twice does no harm
    if size(booking) > trip["places"] - places_taken(ctx, trip["id"]):
        raise Refused(409, "Sorry, there is no place free for you now. "
                           "You are still on the waiting list.")
    ctx.run("UPDATE bookings SET status = 'going' WHERE id = ?", booking["id"])
    notices.accepted(ctx, member, trip, booking, by_organiser)
    return {"status": "going"}


def drop_out(ctx, trip, member, by_organiser):
    require_open(ctx, trip)
    booking = find(ctx, trip["id"], member["id"])
    if booking is None:
        raise Refused(409, "Not signed up for this trip")
    ctx.run("DELETE FROM bookings WHERE id = ?", booking["id"])
    notices.dropped_out(ctx, member, trip, by_organiser)
    if booking["status"] == "going":
        fill_places(ctx, trip)


def release_all_future(ctx, member_id):
    """Give up a departing member's places. Returns the live trips they were on."""
    affected = ctx.all(
        "SELECT t.*, b.status AS booking_status FROM trips t JOIN bookings b ON b.trip_id = t.id "
        "WHERE b.member_id = ? AND t.starts_at > ? ORDER BY t.starts_at",
        member_id, clock.format(ctx.now))
    for trip in affected:
        ctx.run("DELETE FROM bookings WHERE trip_id = ? AND member_id = ?", trip["id"], member_id)
        if trip["booking_status"] == "going":
            fill_places(ctx, trip)
    return [trip for trip in affected if not trip["cancelled"]]
