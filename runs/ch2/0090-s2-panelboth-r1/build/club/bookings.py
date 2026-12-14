"""Places and the waiting list.

The rules, in one place:
* A booking takes one place, or two with a guest, and is never split.
* A free place goes to the first person waiting who fits; anyone skipped keeps their spot.
* In the late window (the last `late_window_hours`) nobody is moved up automatically.
  Those waiting who fit are told, and the first to accept gets it.
* Nothing here ever takes a place away, even if a trip has become over-full.
"""
from datetime import timedelta

from . import clock, mail, notices
from .errors import conflict


def get_trip(tx, trip_id):
    return tx.one("SELECT * FROM trips WHERE id = ?", trip_id)


def has_started(tx, trip):
    return tx.now >= trip["starts_at"]


def is_late(tx, trip):
    window = timedelta(hours=tx.settings.late_window_hours)
    return tx.time >= clock.parse(trip["starts_at"]) - window


def check_open(tx, trip):
    if has_started(tx, trip):
        raise conflict("trip_started", "This trip has already started.")
    if trip["cancelled"]:
        raise conflict("trip_cancelled", "This trip has been cancelled.")


def size(booking):
    return 2 if booking["guest_name"] else 1


def find(tx, trip_id, member_id):
    return tx.one("SELECT * FROM bookings WHERE trip_id = ? AND member_id = ?", trip_id, member_id)


def listed(tx, trip_id, status):
    return tx.all("SELECT b.*, m.name, m.phone FROM bookings b JOIN members m ON m.id = b.member_id"
                  " WHERE b.trip_id = ? AND b.status = ? ORDER BY b.id", trip_id, status)


def places_taken(tx, trip_id):
    return sum(size(booking) for booking in listed(tx, trip_id, "going"))


def free_places(tx, trip):
    return trip["places"] - places_taken(tx, trip["id"])


def someone_waiting_fits(tx, trip):
    free = free_places(tx, trip)
    return any(size(booking) <= free for booking in listed(tx, trip["id"], "waiting"))


def status_of(tx, trip_id, member_id):
    """The reply to sign-up, drop-out, accept and guest removal."""
    booking = find(tx, trip_id, member_id)
    if booking is None:
        return {"status": "none"}
    if booking["status"] == "going":
        return {"status": "going"}
    position = tx.one("SELECT COUNT(*) FROM bookings WHERE trip_id = ? AND status = 'waiting'"
                      " AND id <= ?", trip_id, booking["id"])[0]
    return {"status": "waiting", "position": position}


def settle(tx, trip_id):
    """Pass free places on. Call after anything that could change who fits."""
    trip = get_trip(tx, trip_id)
    if trip["cancelled"] or has_started(tx, trip):
        return
    late = is_late(tx, trip)
    free = free_places(tx, trip)
    for booking in listed(tx, trip_id, "waiting"):
        fits = size(booking) <= free
        if fits and not late:
            free -= size(booking)
            tx.run("UPDATE bookings SET status = 'going', offer_sent = 0 WHERE id = ?",
                   booking["id"])
            mail.withdraw(tx, ["offer"], trip_id, booking["member_id"])
            notices.tell_member(tx, "promoted", trip, booking["member_id"])
        elif fits and not booking["offer_sent"]:
            tx.run("UPDATE bookings SET offer_sent = 1 WHERE id = ?", booking["id"])
            notices.tell_member(tx, "offer", trip, booking["member_id"])
        elif not fits and booking["offer_sent"]:
            tx.run("UPDATE bookings SET offer_sent = 0 WHERE id = ?", booking["id"])
            mail.withdraw(tx, ["offer"], trip_id, booking["member_id"])


def sign_up(tx, actor, trip, member_id, guest_name):
    """Join a trip, or add a guest to an existing booking. Repeating it changes nothing."""
    check_open(tx, trip)
    if guest_name and not tx.settings.guest_limit:
        raise conflict("guest_limit", "Guests cannot be booked at the moment.")
    booking = find(tx, trip["id"], member_id)
    if booking is None:
        _join(tx, actor, trip, member_id, guest_name)
    elif guest_name and guest_name != booking["guest_name"]:
        _add_guest(tx, actor, trip, booking, guest_name)
    return status_of(tx, trip["id"], member_id)


def _join(tx, actor, trip, member_id, guest_name):
    needed = 2 if guest_name else 1
    # In the late window a newcomer may not jump ahead of someone who could use the place.
    queue_first = is_late(tx, trip) and someone_waiting_fits(tx, trip)
    status = "going" if needed <= free_places(tx, trip) and not queue_first else "waiting"
    tx.run("INSERT INTO bookings (trip_id, member_id, status, guest_name) VALUES (?, ?, ?, ?)",
           trip["id"], member_id, status, guest_name)
    tx.log(actor, "signup", member_id, trip["id"])
    if status == "going":
        notices.tell_member(tx, "signup", trip, member_id, guest_name=guest_name or "")
        if is_late(tx, trip):
            notices.tell_contacts(tx, trip, member_id, "has taken a place")
    else:
        position = status_of(tx, trip["id"], member_id)["position"]
        notices.tell_member(tx, "waiting", trip, member_id, position=position,
                            guest_name=guest_name or "")
    settle(tx, trip["id"])


def _add_guest(tx, actor, trip, booking, guest_name):
    member_id = booking["member_id"]
    if booking["guest_name"]:
        raise conflict("guest_limit", "Only one guest can be booked. Remove the current one first.")
    going = booking["status"] == "going"
    if going and (free_places(tx, trip) < 1
                  or (is_late(tx, trip) and someone_waiting_fits(tx, trip))):
        raise conflict("trip_full", "There is no free place for a guest. Your booking is unchanged.")
    tx.run("UPDATE bookings SET guest_name = ? WHERE id = ?", guest_name, booking["id"])
    tx.log(actor, "guest_added", member_id, trip["id"])
    status = "%s has a place with you" if going else "you and %s are waiting for two places"
    notices.tell_member(tx, "guest", trip, member_id, guest_name=guest_name,
                        status=status % guest_name)
    if going and is_late(tx, trip):
        notices.tell_contacts(tx, trip, member_id, "has added a guest")
    settle(tx, trip["id"])


def remove_guest(tx, actor, trip, member_id):
    check_open(tx, trip)
    booking = find(tx, trip["id"], member_id)
    if booking is not None and booking["guest_name"]:
        tx.run("UPDATE bookings SET guest_name = NULL WHERE id = ?", booking["id"])
        tx.log(actor, "guest_removed", member_id, trip["id"])
        notices.tell_member(tx, "guest", trip, member_id, guest_name=booking["guest_name"],
                            status="%s is no longer booked" % booking["guest_name"])
        if booking["status"] == "going" and is_late(tx, trip):
            notices.tell_contacts(tx, trip, member_id, "no longer has a guest")
        settle(tx, trip["id"])
    return status_of(tx, trip["id"], member_id)


def drop_out(tx, actor, trip, member_id, tell_them=True):
    """Leaving a trip you are not on succeeds too: people click twice."""
    check_open(tx, trip)
    booking = find(tx, trip["id"], member_id)
    if booking is not None:
        tx.run("DELETE FROM bookings WHERE id = ?", booking["id"])
        mail.withdraw(tx, ["reminder", "offer"], trip["id"], member_id)
        tx.log(actor, "dropout", member_id, trip["id"])
        if tell_them:
            notices.tell_member(tx, "dropout", trip, member_id)
        if is_late(tx, trip):
            notices.tell_contacts(tx, trip, member_id, "has dropped out" if booking["status"] ==
                                  "going" else "has left the waiting list")
        settle(tx, trip["id"])
    return {"status": "none"}


def accept(tx, actor, trip, member_id):
    check_open(tx, trip)
    booking = find(tx, trip["id"], member_id)
    if booking is None:
        raise conflict("place_gone", "You are not on the waiting list for this trip.")
    if booking["status"] == "waiting":
        if size(booking) > free_places(tx, trip):
            raise conflict("place_gone",
                           "Sorry, that place has gone. You are still on the waiting list.")
        tx.run("UPDATE bookings SET status = 'going', offer_sent = 0 WHERE id = ?", booking["id"])
        mail.withdraw(tx, ["offer"], trip["id"], member_id)
        tx.log(actor, "accept", member_id, trip["id"])
        notices.tell_member(tx, "signup", trip, member_id, guest_name=booking["guest_name"] or "")
        if is_late(tx, trip):
            notices.tell_contacts(tx, trip, member_id, "has taken a free place")
        settle(tx, trip["id"])
    return status_of(tx, trip["id"], member_id)
