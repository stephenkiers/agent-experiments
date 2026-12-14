"""Places and the waiting list.

A booking is one member, plus at most one named guest, and is never split.

* Free places go to the waiting list in order. A booking too big for what is
  free is passed over but keeps its turn.
* In the "late window" before a trip starts, nobody is moved up. Everyone
  waiting is emailed and the first to accept gets the place.
* Nobody gets a free place ahead of someone waiting who could use it.
* Nobody is ever removed because a trip has more people than places.
"""
from . import members, messages, trips, validate
from .errors import Refused


def size(guest_name):
    return 2 if guest_name else 1


def taken(tx, trip_id):
    return tx.one(
        "SELECT COALESCE(SUM(1 + (guest_name IS NOT NULL)), 0) FROM bookings "
        "WHERE trip_id = ? AND status = 'going'", trip_id,
    )[0]


def free_places(tx, trip):
    """Negative if the organiser has cut places below the number going."""
    return trip["places"] - taken(tx, trip["id"])


def find(tx, trip_id, member_id):
    return tx.one("SELECT * FROM bookings WHERE trip_id = ? AND member_id = ?",
                  trip_id, member_id)


def waiting(tx, trip_id):
    return tx.all("SELECT * FROM bookings WHERE trip_id = ? AND status = 'waiting' "
                  "ORDER BY id", trip_id)


def position(tx, booking):
    return tx.one(
        "SELECT COUNT(*) FROM bookings WHERE trip_id = ? AND status = 'waiting' "
        "AND id <= ?", booking["trip_id"], booking["id"],
    )[0]


def status(tx, booking):
    if booking["status"] == "going":
        return {"status": "going"}
    return {"status": "waiting", "position": position(tx, booking)}


def in_late_window(tx, trip):
    return trip["starts_at"] - tx.now <= tx.config["late_window_hours"] * 3600


def _someone_waiting_fits(tx, trip_id, free):
    return any(size(b["guest_name"]) <= free for b in waiting(tx, trip_id))


def _give_place(tx, booking_id):
    tx.run("UPDATE bookings SET status = 'going' WHERE id = ?", booking_id)


def fill(tx, trip_id, free_before):
    """Deal with free places after anything that may have changed them.

    `free_before` is what was free beforehand; in the late window the waiting
    list is only emailed when that number has gone up.
    """
    trip = trips.get(tx, trip_id)
    if trip["cancelled"] or trip["starts_at"] <= tx.now:
        return
    free = free_places(tx, trip)
    if in_late_window(tx, trip):
        if free > max(free_before, 0):
            for booking in waiting(tx, trip_id):
                member = members.get(tx, booking["member_id"])
                guest = booking["guest_name"]
                messages.place_offered(tx, member, trip, guest, size(guest) <= free)
        return
    for booking in waiting(tx, trip_id):
        if size(booking["guest_name"]) <= free:
            _give_place(tx, booking["id"])
            free -= size(booking["guest_name"])
            member = members.get(tx, booking["member_id"])
            messages.given_place(tx, member, trip, booking["guest_name"])


def _subject(tx, actor, data):
    """The member being acted for: yourself, or anyone if you are an organiser."""
    member_id = data.get("member_id")
    if member_id is None or (type(member_id) is int and member_id == actor["id"]):
        return actor, False
    if not actor["organiser"]:
        raise Refused(403, "only an organiser can do that for someone else")
    return members.get(tx, member_id), True


def _open_trip(tx, trip_id):
    trip = trips.get(tx, trip_id)
    if trip["cancelled"]:
        raise Refused(409, "this trip has been cancelled")
    if trip["starts_at"] <= tx.now:
        raise Refused(409, "this trip has already started")
    return trip


def sign_up(tx, actor, trip_id, data):
    """Book a place, or change the guest on an existing booking.

    Leaving guest_name out changes nothing about an existing guest; sending
    null or "" removes them.
    """
    member, by_organiser = _subject(tx, actor, data)
    trip = _open_trip(tx, trip_id)
    guest = validate.text(data.get("guest_name"), "guest_name", required=False) or None
    booking = find(tx, trip_id, member["id"])

    if booking is not None:
        if "guest_name" in data and guest != booking["guest_name"]:
            _change_guest(tx, member, trip, booking, guest, by_organiser)
        return status(tx, find(tx, trip_id, member["id"]))

    free = free_places(tx, trip)
    fits = size(guest) <= free and not _someone_waiting_fits(tx, trip_id, free)
    tx.run("INSERT INTO bookings (trip_id, member_id, status, guest_name) "
           "VALUES (?, ?, ?, ?)",
           trip_id, member["id"], "going" if fits else "waiting", guest)
    booking = find(tx, trip_id, member["id"])
    if fits:
        messages.signed_up(tx, member, trip, guest, by_organiser)
    else:
        messages.joined_waiting_list(tx, member, trip, guest,
                                     position(tx, booking), by_organiser)
        # Only possible in the late window: they join an offer already open.
        if size(guest) <= free:
            messages.place_offered(tx, member, trip, guest, True)
    return status(tx, booking)


def _change_guest(tx, member, trip, booking, guest, by_organiser):
    free = free_places(tx, trip)
    extra = size(guest) - size(booking["guest_name"])
    if extra > 0:
        if booking["status"] == "going":
            no_room = free < extra or _someone_waiting_fits(tx, trip["id"], free)
        else:
            no_room = free < size(guest)
        if no_room:
            raise Refused(409, "There is no free place for a guest. "
                               "The booking has not been changed.")
    tx.run("UPDATE bookings SET guest_name = ? WHERE id = ?", guest, booking["id"])
    messages.guest_changed(tx, member, trip, guest, by_organiser)
    if extra < 0:
        # A waiting pair that becomes one person may now fit where it didn't.
        newly_fits = booking["status"] == "waiting" and free == 1
        if newly_fits and in_late_window(tx, trip):
            messages.place_offered(tx, member, trip, None, True)
        else:
            fill(tx, trip["id"], free)


def accept(tx, actor, trip_id, data):
    """Take a free place from the waiting list."""
    member, by_organiser = _subject(tx, actor, data)
    trip = _open_trip(tx, trip_id)
    booking = find(tx, trip_id, member["id"])
    if booking is None:
        raise Refused(409, "not on the waiting list for this trip")
    if booking["status"] == "going":
        return status(tx, booking)
    if free_places(tx, trip) < size(booking["guest_name"]):
        raise Refused(409, "sorry, there is no longer a free place")
    _give_place(tx, booking["id"])
    messages.signed_up(tx, member, trip, booking["guest_name"], by_organiser)
    return {"status": "going"}


def drop_out(tx, actor, trip_id, data):
    member, by_organiser = _subject(tx, actor, data)
    trip = _open_trip(tx, trip_id)
    booking = find(tx, trip_id, member["id"])
    if booking is None:
        raise Refused(409, "not signed up for this trip")
    free = free_places(tx, trip)
    tx.run("DELETE FROM bookings WHERE id = ?", booking["id"])
    messages.dropped_out(tx, member, trip, by_organiser)
    fill(tx, trip_id, free)


def release_all(tx, member_id):
    """Free a removed member's places on trips that haven't started."""
    upcoming = tx.all(
        "SELECT trips.* FROM bookings JOIN trips ON trips.id = trip_id "
        "WHERE member_id = ? AND starts_at > ? AND NOT cancelled", member_id, tx.now,
    )
    for trip in upcoming:
        free = free_places(tx, trip)
        tx.run("DELETE FROM bookings WHERE trip_id = ? AND member_id = ?",
               trip["id"], member_id)
        fill(tx, trip["id"], free)
