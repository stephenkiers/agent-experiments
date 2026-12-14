"""Places and waiting lists: who is going, and who gets a place that comes free.

The rules, all first come, first served:

* A booking is one place, or two with a guest.
* A free place goes to the first person waiting whose booking fits. Someone with
  a guest is passed over while only one place is free, and keeps their position.
* In the last `late_window_hours` nobody is moved up automatically. Those who
  were waiting when the place came free are emailed, and the first to accept
  gets it.
* Once a trip starts (or is cancelled) its bookings are a record and do not change.
"""
from datetime import timedelta

from . import members, messages
from .clock import fmt, parse
from .errors import ApiError

# --- Reading ---------------------------------------------------------------


def get_trip(app, trip_id):
    trip = app.one("SELECT * FROM trips WHERE id = ?", trip_id)
    if trip is None:
        raise ApiError(404, "There is no such trip.")
    return trip


def has_started(app, trip) -> bool:
    return app.clock.now() >= parse(trip["starts_at"])


def check_open(app, trip):
    """Refuse changes to a trip that has started or been cancelled."""
    if trip["cancelled"]:
        raise ApiError(409, "This trip has been cancelled.")
    if has_started(app, trip):
        raise ApiError(409, "The trip has started, so this can no longer be changed.")


def size(booking) -> int:
    return 2 if booking["guest_name"] else 1


def of_trip(app, trip_id, status):
    """Bookings of one status in sign-up order, with each member's details."""
    return app.all(
        "SELECT b.*, m.name, m.phone, m.email FROM bookings b "
        "JOIN members m ON m.id = b.member_id "
        "WHERE b.trip_id = ? AND b.status = ? ORDER BY b.id", trip_id, status)


def places_taken(app, trip_id) -> int:
    return sum(size(b) for b in of_trip(app, trip_id, "going"))


def free_places(app, trip) -> int:
    """Negative if the trip is over-full after its places were reduced."""
    return trip["places"] - places_taken(app, trip["id"])


def find(app, trip_id, member_id):
    return app.one("SELECT * FROM bookings WHERE trip_id = ? AND member_id = ?", trip_id, member_id)


def position(app, booking) -> int:
    return app.one("SELECT COUNT(*) AS n FROM bookings WHERE trip_id = ? AND status = 'waiting' "
                   "AND id <= ?", booking["trip_id"], booking["id"])["n"]


def status_of(app, booking) -> dict:
    if booking["status"] == "going":
        return {"status": "going"}
    return {"status": "waiting", "position": position(app, booking)}


def in_late_window(app, trip) -> bool:
    window = timedelta(hours=app.config.late_window_hours)
    return app.clock.now() >= parse(trip["starts_at"]) - window


def _someone_waiting_fits(app, trip, free) -> bool:
    return any(size(b) <= free for b in of_trip(app, trip["id"], "waiting"))


# --- Giving out places -----------------------------------------------------

def _give_place(app, booking_id):
    app.run("UPDATE bookings SET status = 'going', offered = 0 WHERE id = ?", booking_id)


def fill(app, trip):
    """Deal with free places. Call this when places have come free."""
    if trip["cancelled"] or has_started(app, trip):
        return
    free = free_places(app, trip)
    waiting = of_trip(app, trip["id"], "waiting")
    if in_late_window(app, trip):
        if not any(size(b) <= free for b in waiting):
            return
        app.run("UPDATE bookings SET offered = 1 WHERE trip_id = ? AND status = 'waiting'",
                trip["id"])
        for booking in waiting:
            if size(booking) <= free:
                messages.offer(app, booking, trip)
        return
    for booking in waiting:
        if size(booking) <= free:
            _give_place(app, booking["id"])
            free -= size(booking)
            messages.promoted(app, booking, trip, booking)


def _waiting_list_changed(app, trip):
    """If nobody who was offered a late place can still take it, offer it on."""
    if not in_late_window(app, trip):
        fill(app, trip)
        return
    free = free_places(app, trip)
    if not any(b["offered"] and size(b) <= free for b in of_trip(app, trip["id"], "waiting")):
        fill(app, trip)


# --- What members (and organisers for them) can do -------------------------

def sign_up(app, trip, member, data, by_organiser):
    """Sign a member up, or, if already signed up, change their guest."""
    check_open(app, trip)
    guest = data.get("guest_name")
    if guest is not None and not isinstance(guest, str):
        raise ApiError(400, "'guest_name' must be text.")
    guest = (guest or "").strip() or None

    booking = find(app, trip["id"], member["id"])
    if booking:
        if "guest_name" in data:
            _change_guest(app, trip, member, booking, guest, by_organiser)
        return status_of(app, find(app, trip["id"], member["id"]))

    free = free_places(app, trip)
    needed = 2 if guest else 1
    # Newcomers never take a place that someone already waiting could use.
    status = ("going" if needed <= free and not _someone_waiting_fits(app, trip, free)
              else "waiting")
    app.run("INSERT INTO bookings (trip_id, member_id, status, guest_name) VALUES (?, ?, ?, ?)",
            trip["id"], member["id"], status, guest)
    booking = find(app, trip["id"], member["id"])
    if status == "going":
        messages.going(app, member, trip, booking, by_organiser)
    else:
        messages.waiting(app, member, trip, booking, position(app, booking), by_organiser)
    return status_of(app, booking)


def _change_guest(app, trip, member, booking, guest, by_organiser):
    if guest == booking["guest_name"]:
        return
    going = booking["status"] == "going"
    if guest and not booking["guest_name"]:
        free = free_places(app, trip)
        if free < 1:
            raise ApiError(409, "The trip is full, so you can't add a guest. "
                                "Your own booking has not changed.")
        if going and _someone_waiting_fits(app, trip, free):
            raise ApiError(409, "The free place is for people on the waiting list, so you "
                                "can't add a guest. Your own booking has not changed.")
    app.run("UPDATE bookings SET guest_name = ? WHERE id = ?", guest, booking["id"])
    booking_now = find(app, trip["id"], member["id"])
    if going:
        messages.going(app, member, trip, booking_now, by_organiser)
    else:
        messages.waiting(app, member, trip, booking_now, position(app, booking_now), by_organiser)
    if booking["guest_name"] and not guest:
        if going:
            fill(app, trip)
        else:
            _waiting_list_changed(app, trip)


def drop_out(app, trip, member, by_organiser):
    check_open(app, trip)
    booking = find(app, trip["id"], member["id"])
    if booking is None:
        raise ApiError(409, "Not signed up for this trip.")
    messages.dropped_out(app, member, trip, by_organiser)
    _release(app, trip, booking)


def _release(app, trip, booking):
    app.run("DELETE FROM bookings WHERE id = ?", booking["id"])
    if booking["status"] == "going":
        fill(app, trip)
    else:
        _waiting_list_changed(app, trip)


def release_all(app, member_id):
    """Take a departing member off every trip still to come."""
    rows = app.all("SELECT b.* FROM bookings b JOIN trips t ON t.id = b.trip_id "
                   "WHERE b.member_id = ? AND t.starts_at > ? AND NOT t.cancelled",
                   member_id, fmt(app.clock.now()))
    for booking in rows:
        _release(app, get_trip(app, booking["trip_id"]), booking)


def accept(app, trip, member_id, by_organiser):
    """Take a place offered in the late window."""
    check_open(app, trip)
    member = members.get(app, member_id)
    booking = find(app, trip["id"], member_id)
    if booking is None:
        raise ApiError(409, "Not on the waiting list for this trip.")
    if booking["status"] == "going":
        return {"status": "going"}
    free = free_places(app, trip)
    if not booking["offered"] or free < 1:
        raise ApiError(409, "Sorry, there is no free place to accept.")
    if free < size(booking):
        raise ApiError(409, "Only one place is free. Remove your guest if you want to take it.")
    _give_place(app, booking["id"])
    messages.going(app, member, trip, booking, by_organiser)
    return {"status": "going"}
