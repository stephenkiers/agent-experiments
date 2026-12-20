"""Places, guests and the waiting list.

Outside the late window a freed place goes to the first person waiting who fits.
Inside it, everyone waiting is offered the place and the first to accept gets it.
Callers hold a transaction.
"""
from datetime import timedelta

from . import notices
from .clock import parse
from .errors import Refused


def has_started(club, trip):
    return club.clock.now() >= parse(trip["starts_at"])


def in_late_window(club, trip):
    window = timedelta(hours=club.config["late_window_hours"])
    return club.clock.now() >= parse(trip["starts_at"]) - window


def check_signups_open(club, trip):
    """Refuses anything that would add a person too close to the start."""
    hours = club.config["signup_closes_hours"]
    # Compared in seconds: a very large setting would overflow a timedelta.
    left = (parse(trip["starts_at"]) - club.clock.now()).total_seconds()
    if hours and left < hours * 3600:
        raise Refused("signups_closed", "Sign-ups for this trip have closed.")


def check_open(club, trip):
    if trip["cancelled"]:
        raise Refused("trip_cancelled", "This trip has been cancelled.")
    if has_started(club, trip):
        raise Refused("trip_started", "This trip has already started.")


def party_size(guest_name):
    return 2 if guest_name else 1


def bookings(club, trip_id, status):
    """In sign-up order, with each member's details."""
    return club.db.all(
        "SELECT b.*, m.name, m.phone, m.email FROM bookings b JOIN members m "
        "ON m.id = b.member_id WHERE b.trip_id = ? AND b.status = ? ORDER BY b.id",
        trip_id, status)


def find(club, trip_id, member_id):
    return club.db.one("SELECT * FROM bookings WHERE trip_id = ? AND member_id = ?",
                       trip_id, member_id)


def places_taken(club, trip_id):
    return club.db.one(
        "SELECT COALESCE(SUM(1 + (guest_name IS NOT NULL)), 0) FROM bookings "
        "WHERE trip_id = ? AND status = 'going'", trip_id)[0]


def free_places(club, trip):
    return trip["places"] - places_taken(club, trip["id"])


def standing(club, trip, member_id):
    """Where a member stands: {"status": ..., and "position" if waiting}."""
    booking = find(club, trip["id"], member_id)
    if booking is None:
        return {"status": "none"}
    if booking["status"] == "going":
        return {"status": "going"}
    position = club.db.one(
        "SELECT COUNT(*) FROM bookings WHERE trip_id = ? AND status = 'waiting' AND id <= ?",
        trip["id"], booking["id"])[0]
    return {"status": "waiting", "position": position}


def settle(club, trip, freed=False):
    """Pass free places on. Safe to call at any time.

    freed: a place has just come free, so in the late window everyone waiting hears again,
    even if they were offered an earlier one.
    """
    if trip["cancelled"] or has_started(club, trip):
        return
    free = free_places(club, trip)
    waiting = bookings(club, trip["id"], "waiting")
    late = in_late_window(club, trip)
    if free <= 0 or not late:
        club.db.run("UPDATE bookings SET offered = 0 WHERE trip_id = ? AND offered", trip["id"])
    if free <= 0:
        return
    if late:
        for booking in waiting:
            if freed or not booking["offered"]:
                _offer(club, trip, booking)
        return
    for booking in waiting:
        # Someone whose pair does not fit is passed over, but keeps their spot.
        if party_size(booking["guest_name"]) <= free:
            free -= party_size(booking["guest_name"])
            _give_place(club, trip, booking, booking["guest_name"])
            club.record("promoted", member=booking, trip_id=trip["id"])


def _offer(club, trip, booking):
    club.db.run("UPDATE bookings SET offered = 1 WHERE id = ?", booking["id"])
    notices.tell(club, "offer", trip, booking, booking["guest_name"])


def _give_place(club, trip, booking, guest_name):
    club.db.run("UPDATE bookings SET status = 'going', offered = 0, guest_name = ? WHERE id = ?",
                guest_name, booking["id"])
    notices.tell(club, "promoted", trip, booking, guest_name)


def sign_up(club, trip, member, actor, guest_name):
    check_open(club, trip)
    booking = find(club, trip["id"], member["id"])
    if booking:
        if guest_name and guest_name != booking["guest_name"]:
            _set_guest(club, trip, member, actor, booking, guest_name)
        return standing(club, trip, member["id"])
    check_signups_open(club, trip)
    if guest_name:
        _check_guests_allowed(club)

    # In the late window nobody jumps ahead of people already waiting.
    queue_first = in_late_window(club, trip) and bool(bookings(club, trip["id"], "waiting"))
    fits = party_size(guest_name) <= free_places(club, trip)
    status = "going" if fits and not queue_first else "waiting"
    if status == "waiting":
        _check_waiting_list_open(club, trip)
    club.db.run("INSERT INTO bookings (trip_id, member_id, status, guest_name) VALUES (?, ?, ?, ?)",
                trip["id"], member["id"], status, guest_name or None)
    club.record("signed_up", actor, member, trip["id"])
    where = standing(club, trip, member["id"])
    if status == "going":
        notices.tell(club, "signed_up", trip, member, guest_name)
    else:
        notices.tell(club, "waiting", trip, member, guest_name, position=where["position"])
    settle(club, trip)
    return where


def _check_waiting_list_open(club, trip):
    """Refuses a new booking on a waiting list that is at, or over, the trip's limit."""
    limit = trip["reserve_limit"]
    if limit is None or len(bookings(club, trip["id"], "waiting")) < limit:
        return
    raise Refused("waiting_list_full",
                  "This trip is full and has no waiting list." if limit == 0
                  else "This trip is full and so is its waiting list.")


def _check_guests_allowed(club):
    if club.config["guest_limit"] < 1:
        raise Refused("guests_not_allowed", "Guests cannot be brought on trips.")


def _set_guest(club, trip, member, actor, booking, guest_name):
    """Add a guest to an existing booking, or rename the one there."""
    adding = booking["guest_name"] is None
    if adding:
        check_signups_open(club, trip)
        _check_guests_allowed(club)
        # A guest never waits alone, and never takes a place someone waiting could use.
        someone_could_use_it = any(
            in_late_window(club, trip) or party_size(w["guest_name"]) <= free_places(club, trip)
            for w in bookings(club, trip["id"], "waiting"))
        if booking["status"] == "waiting" or free_places(club, trip) < 1 or someone_could_use_it:
            raise Refused("no_place_free", "There is no place free for a guest. "
                          "Your booking has not changed.")
    club.db.run("UPDATE bookings SET guest_name = ? WHERE id = ?", guest_name, booking["id"])
    club.record("guest_added" if adding else "guest_changed", actor, member, trip["id"])
    notices.tell(club, "guest_changed", trip, member, guest_name)
    settle(club, trip)


def remove_guest(club, trip, member, actor):
    check_open(club, trip)
    booking = find(club, trip["id"], member["id"])
    if booking and booking["guest_name"]:
        club.db.run("UPDATE bookings SET guest_name = NULL WHERE id = ?", booking["id"])
        club.record("guest_removed", actor, member, trip["id"])
        notices.tell(club, "guest_changed", trip, member)
        # A waiting member losing a guest frees nothing, but may now fit.
        settle(club, trip, freed=booking["status"] == "going")
    return standing(club, trip, member["id"])


def drop_out(club, trip, member, actor):
    """Succeeds when the member is not on the trip too: people click twice."""
    booking = find(club, trip["id"], member["id"])
    if has_started(club, trip) or booking:
        check_open(club, trip)
    if booking:
        notices.tell(club, "dropped_out", trip, member)
        remove(club, trip, booking, member, actor)
    return {"status": "none"}


def remove(club, trip, booking, member, actor):
    """Take a booking off an open trip and pass on anything it frees."""
    club.db.run("DELETE FROM bookings WHERE id = ?", booking["id"])
    club.record("dropped_out", actor, member, trip["id"])
    held_place = booking["status"] == "going"
    if held_place and in_late_window(club, trip):
        notices.late_dropout(club, trip, member, bookings(club, trip["id"], "waiting"))
    settle(club, trip, freed=held_place)


def accept(club, trip, member, actor):
    check_open(club, trip)
    booking = find(club, trip["id"], member["id"])
    if booking is None:
        raise Refused("not_waiting", "You are not on the waiting list for this trip.")
    if booking["status"] == "going":
        return {"status": "going"}
    free = free_places(club, trip)
    if free < 1 or not in_late_window(club, trip):
        raise Refused("no_place_free", "There is no place free to accept. "
                      "You are still on the waiting list.")
    booking = {**booking, "name": member["name"], "email": member["email"]}
    guest_name = booking["guest_name"]
    if party_size(guest_name) > free:
        guest_name = None
        club.record("guest_removed", actor, member, trip["id"])
    _give_place(club, trip, booking, guest_name)
    club.record("accepted", actor, member, trip["id"])
    settle(club, trip)
    return {"status": "going"}
