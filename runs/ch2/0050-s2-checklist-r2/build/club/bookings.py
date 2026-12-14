"""Places and waiting lists: the club's rules about who gets to go.

* A booking is one member, with or without one guest.  Both take a place, and
  they get places together or not at all.
* When places come free they go to the waiting list in order, passing over (but
  not moving) anyone who needs more places than are left.
* In the last `late_window_hours` nobody is moved up automatically.  Those who
  could use a free place are emailed and the first to accept gets it.
* Nobody is ever removed because a trip has too few places for those going.

Organisers acting for a member follow the same rules.
"""

from datetime import timedelta

from . import clock, messages, trips, validate
from .errors import Refused


def signup(work, actor, trip_id, body):
    """Join a trip, or add or rename a guest on an existing booking."""
    member = _target(work, actor, body)
    trip = _open_trip(work, trip_id)
    guest = None
    if body.get("guest_name") is not None:
        guest = validate.text(body["guest_name"], "guest_name", longest=100)
    booking = _find(work, trip_id, member["id"])
    free = trip["places"] - places_taken(work, trip_id)

    if booking is not None:
        if guest is not None and guest != booking["guest_name"]:
            _set_guest(work, trip, member, booking, guest, free)
        return describe(work, trip_id, member["id"], brief=True)

    if free < 0:
        raise Refused(409, "This trip has more people than places and is not taking sign-ups")
    size = 2 if guest else 1
    # A free place that someone waiting could use is theirs to accept first.
    held = _anyone_fits(work, trip_id, free)
    status = "going" if size <= free and not held else "waiting"
    work.run("INSERT INTO bookings (trip_id, member_id, guest_name, status) "
             "VALUES (?, ?, ?, ?)", trip_id, member["id"], guest, status)
    result = describe(work, trip_id, member["id"], brief=True)
    if status == "going":
        messages.got_place(work, member, trip, guest)
    else:
        messages.waiting(work, member, trip, guest, result["position"])
        if size <= free:  # only possible late on: they may accept it too
            messages.place_offered(work, member, trip)
    return result


def accept(work, actor, trip_id, body):
    """Take a free place from the waiting list.  First come, first served."""
    member = _target(work, actor, body)
    trip = _open_trip(work, trip_id)
    booking = _find(work, trip_id, member["id"])
    if booking is None:
        raise Refused(409, "You are not on the waiting list for this trip")
    if booking["status"] == "waiting":
        free = trip["places"] - places_taken(work, trip_id)
        if _size(booking) > free:
            raise Refused(409, "Sorry, there is no place free for you. You are still waiting")
        _move_up(work, booking)
        messages.got_place(work, member, trip, booking["guest_name"])
    return {"status": "going"}


def dropout(work, actor, trip_id, body):
    """Leave a trip, or with `guest_only` just withdraw the guest."""
    member = _target(work, actor, body)
    trip = _open_trip(work, trip_id)
    guest_only = validate.flag(body.get("guest_only", False), "guest_only")
    booking = _find(work, trip_id, member["id"])
    if booking is None:
        raise Refused(409, "Not signed up for this trip")
    guest = booking["guest_name"]
    going = booking["status"] == "going"

    if guest_only:
        if not guest:
            raise Refused(409, "There is no guest on this booking")
        work.run("UPDATE bookings SET guest_name = NULL WHERE id = ?", booking["id"])
        messages.guest_removed(work, member, trip, guest)
    else:
        work.run("DELETE FROM bookings WHERE id = ?", booking["id"])
        messages.dropped_out(work, member, trip, guest)

    if going:
        if is_late(work, trip) and actor["id"] == member["id"] and not guest_only:
            messages.late_dropout(work, trip, member, guest)
        fill_places(work, trip_id)
    elif guest_only and not is_late(work, trip):
        fill_places(work, trip_id)  # alone, they may now fit


def fill_places(work, trip_id):
    """Deal with places that have come free on a trip."""
    trip = trips.get(work, trip_id)
    if trip["cancelled"] or trips.has_started(work, trip):
        return
    free = trip["places"] - places_taken(work, trip_id)
    for booking in on_trip(work, trip_id):
        if booking["status"] != "waiting" or _size(booking) > free:
            continue
        if is_late(work, trip):
            messages.place_offered(work, booking, trip)
        else:
            _move_up(work, work.one("SELECT * FROM bookings WHERE id = ?",
                                    booking["booking_id"]))
            messages.moved_up(work, booking, trip, booking["guest_name"])
            free -= _size(booking)


def release_all(work, member_id):
    """Take a member off every trip still to come.  Returns the trips' titles."""
    rows = work.all(
        "SELECT b.id, b.status, t.id AS trip_id, t.title FROM bookings b "
        "JOIN trips t ON t.id = b.trip_id "
        "WHERE b.member_id = ? AND t.starts_at > ? AND NOT t.cancelled ORDER BY t.starts_at",
        member_id, clock.stored(work.now))
    for row in rows:
        work.run("DELETE FROM bookings WHERE id = ?", row["id"])
        if row["status"] == "going":
            fill_places(work, row["trip_id"])
    return [row["title"] for row in rows]


def is_late(work, trip):
    window = timedelta(hours=work.config.late_window_hours)
    return work.now >= clock.from_stored(trip["starts_at"]) - window


def places_taken(work, trip_id):
    return work.one(
        "SELECT COALESCE(SUM(1 + (guest_name IS NOT NULL)), 0) FROM bookings "
        "WHERE trip_id = ? AND status = 'going'", trip_id)[0]


def on_trip(work, trip_id):
    """Everyone going or waiting, in the order they signed up.  Each row is the
    member (`id` is the member's) together with their booking."""
    return work.all(
        "SELECT m.*, b.id AS booking_id, b.status, b.guest_name FROM bookings b "
        "JOIN members m ON m.id = b.member_id WHERE b.trip_id = ? ORDER BY b.id", trip_id)


def describe(work, trip_id, member_id, brief=False):
    """A member's standing on a trip, or None if they are not on it."""
    booking = _find(work, trip_id, member_id)
    if booking is None:
        return None
    result = {"status": booking["status"]}
    if booking["status"] == "waiting":
        result["position"] = work.one(
            "SELECT COUNT(*) FROM bookings WHERE trip_id = ? AND status = 'waiting' "
            "AND id <= ?", trip_id, booking["id"])[0]
    if booking["guest_name"] and not brief:
        result["guest_name"] = booking["guest_name"]
    return result


def _target(work, actor, body):
    """Who a request is about: the caller, or whoever an organiser names."""
    member_id = body.get("member_id", actor["id"])
    if type(member_id) is not int:
        raise Refused(400, "'member_id' must be a member's id")
    if member_id != actor["id"] and not actor["organiser"]:
        raise Refused(403, "Only an organiser can do that for someone else")
    member = work.one("SELECT * FROM members WHERE id = ? AND active", member_id)
    if member is None:
        raise Refused(404, "No such member")
    return member


def _open_trip(work, trip_id):
    trip = trips.get(work, trip_id)
    if trip["cancelled"]:
        raise Refused(409, "This trip has been cancelled")
    if trips.has_started(work, trip):
        raise Refused(409, "This trip has already started")
    return trip


def _set_guest(work, trip, member, booking, guest, free):
    if booking["guest_name"] is None:
        # A guest never waits alone: there must be room for them now, and for
        # the member too if the member is still waiting.
        going = booking["status"] == "going"
        needed = 1 if going else 2
        if free < needed or (going and _anyone_fits(work, trip["id"], free)):
            raise Refused(409, "There is no room for a guest. Your booking is unchanged")
    work.run("UPDATE bookings SET guest_name = ? WHERE id = ?", guest, booking["id"])
    messages.guest_added(work, member, trip, guest)


def _anyone_fits(work, trip_id, free):
    return any(b["status"] == "waiting" and _size(b) <= free for b in on_trip(work, trip_id))


def _size(booking):
    return 2 if booking["guest_name"] else 1


def _find(work, trip_id, member_id):
    return work.one("SELECT * FROM bookings WHERE trip_id = ? AND member_id = ?",
                    trip_id, member_id)


def _move_up(work, booking):
    work.run("UPDATE bookings SET status = 'going' WHERE id = ?", booking["id"])
