"""Places and waiting lists: the club's rules about who gets to go.

A booking is one member plus any guests; it goes or waits as a whole. More than
`late_window_hours` before the start, free places are given out in queue order.
Inside that window nobody is moved up: everyone waiting is emailed and the first
to accept gets the place.
"""

import json

from . import messages
from .errors import Refused, bad_request


# --- reading ---------------------------------------------------------------

def guests_of(booking):
    return json.loads(booking["guests"])


def size(booking):
    return 1 + len(guests_of(booking))


def of_trip(tx, trip_id):
    """Every booking on a trip with its member's details, in queue order."""
    return tx.all(
        "SELECT b.*, m.name, m.phone, m.email, m.active FROM bookings b"
        " JOIN members m ON m.id = b.member_id WHERE b.trip_id = ? ORDER BY b.id", trip_id)


def get(tx, trip_id, member_id):
    return tx.one(
        "SELECT * FROM bookings WHERE trip_id = ? AND member_id = ?", trip_id, member_id)


def waiting(tx, trip_id):
    return [b for b in of_trip(tx, trip_id) if not b["going"]]


def places_taken(tx, trip_id):
    return sum(size(b) for b in of_trip(tx, trip_id) if b["going"])


def free_places(tx, trip):
    """Places not taken. Negative when an organiser has cut places below the number going."""
    return trip["places"] - places_taken(tx, trip["id"])


def is_late(tx, trip):
    return trip["starts_at"] - tx.now <= tx.config.late_window_hours * 3600


def status(tx, trip_id, member_id):
    booking = get(tx, trip_id, member_id)
    if booking is None:
        return {"status": "not_going"}
    if booking["going"]:
        return {"status": "going"}
    queue = [b["member_id"] for b in waiting(tx, trip_id)]
    return {"status": "waiting", "position": queue.index(member_id) + 1}


def require_open(tx, trip):
    if trip["cancelled"]:
        raise Refused("This trip has been cancelled.")
    if tx.now >= trip["starts_at"]:
        raise Refused("This trip has already started.")


# --- changing --------------------------------------------------------------

def sign_up(tx, trip, member, own, guests):
    """Sign a member up, or change the guests on their booking.

    `guests` is a list of names, or None to leave any guests as they are.
    """
    require_open(tx, trip)
    booking = get(tx, trip["id"], member["id"])
    old = guests_of(booking) if booking else []
    if booking and (guests is None or guests == old):
        return status(tx, trip["id"], member["id"])
    new = old if guests is None else guests
    _check_guest_limit(tx, new, len(old))
    free = free_places(tx, trip)

    if booking is None:
        going = _may_take(tx, trip, 1 + len(new), free)
        tx.run(
            "INSERT INTO bookings (trip_id, member_id, going, guests) VALUES (?, ?, ?, ?)",
            trip["id"], member["id"], going, json.dumps(new))
        what = "you have a place" if going else "you are on the waiting list"
    else:
        extra = len(new) - len(old)
        if booking["going"] and extra > 0 and not _may_take(tx, trip, extra, free):
            raise Refused("There is no free place for a guest. Your own place is unchanged.")
        tx.run("UPDATE bookings SET guests = ? WHERE id = ?", json.dumps(new), booking["id"])
        what = "your guest has changed"
        places_changed(tx, trip, free)

    _confirm(tx, trip, member, own, what)
    return status(tx, trip["id"], member["id"])


def accept(tx, trip, member, own):
    """Take a free place from the waiting list in the last hours before a trip."""
    require_open(tx, trip)
    booking = get(tx, trip["id"], member["id"])
    if booking is None:
        raise Refused("You are not on the waiting list for this trip.")
    if booking["going"]:
        return {"status": "going"}
    if not is_late(tx, trip):
        raise Refused("Places are given out automatically at the moment; there is nothing to accept.")
    if size(booking) > free_places(tx, trip):
        raise Refused("Sorry, there is not enough room. You are still on the waiting list.")
    tx.run("UPDATE bookings SET going = 1 WHERE id = ?", booking["id"])
    _confirm(tx, trip, member, own, "you have a place")
    return {"status": "going"}


def drop_out(tx, trip, member, own):
    require_open(tx, trip)
    booking = get(tx, trip["id"], member["id"])
    if booking is not None:
        messages.dropped_out(tx, member, trip, own)
        _release(tx, trip, booking, member)
    return {"status": "not_going"}


def release_all(tx, member):
    """Free a removed member's places and waiting spots on trips yet to start."""
    rows = tx.all(
        "SELECT t.* FROM trips t JOIN bookings b ON b.trip_id = t.id"
        " WHERE b.member_id = ? AND t.starts_at > ?", member["id"], tx.now)
    for trip in rows:
        _release(tx, trip, get(tx, trip["id"], member["id"]), member)


def places_changed(tx, trip, free_before):
    """Call after anything that may have freed places; `free_before` is from before it."""
    if trip["cancelled"] or tx.now >= trip["starts_at"]:
        return
    if not is_late(tx, trip):
        fill(tx, trip)
        return
    free = free_places(tx, trip)
    if free > max(free_before, 0):
        for booking in waiting(tx, trip["id"]):
            messages.place_offer(tx, _recipient(booking), trip, free, guests_of(booking))


def fill(tx, trip):
    """Outside the late window, move waiting bookings up in order while they fit.

    A booking too big for what is left stays where it is and the next is considered.
    """
    if trip["cancelled"] or tx.now >= trip["starts_at"] or is_late(tx, trip):
        return
    free = free_places(tx, trip)
    for booking in waiting(tx, trip["id"]):
        if size(booking) <= free:
            free -= size(booking)
            tx.run("UPDATE bookings SET going = 1 WHERE id = ?", booking["id"])
            messages.got_place(tx, _recipient(booking), trip, guests_of(booking))


def _recipient(booking):
    return {"name": booking["name"], "email": booking["email"]}


def _may_take(tx, trip, wanted, free):
    """Whether places can be taken directly without jumping ahead of anyone waiting."""
    return wanted <= free and not any(size(b) <= free for b in waiting(tx, trip["id"]))


def _check_guest_limit(tx, guests, had):
    limit = tx.config.guest_limit
    if len(guests) > max(limit, had):
        if limit == 0:
            raise bad_request("Guests are not allowed.")
        raise bad_request("You can bring at most %d guest%s." % (limit, "" if limit == 1 else "s"))


def _confirm(tx, trip, member, own, what):
    booking = get(tx, trip["id"], member["id"])
    state = status(tx, trip["id"], member["id"])
    can_accept = (not booking["going"] and is_late(tx, trip)
                  and size(booking) <= free_places(tx, trip))
    messages.booking_status(
        tx, member, trip, bool(booking["going"]), guests_of(booking),
        state.get("position"), can_accept, own, what)


def _release(tx, trip, booking, member):
    free_before = free_places(tx, trip)
    tx.run("DELETE FROM bookings WHERE id = ?", booking["id"])
    # A reminder still waiting to be sent is no longer wanted.
    unsent = tx.run(
        "DELETE FROM mail WHERE kind = 'reminder' AND trip_id = ? AND recipient = ?",
        trip["id"], member["email"]).rowcount
    if unsent:
        tx.run("DELETE FROM reminders WHERE trip_id = ? AND member_id = ?",
               trip["id"], member["id"])
    if trip["cancelled"]:
        return
    if booking["going"] and is_late(tx, trip):
        for address in contact_addresses(tx, trip["id"]):
            messages.late_dropout(tx, address, trip, member["name"], free_places(tx, trip))
    places_changed(tx, trip, free_before)


def contact_addresses(tx, trip_id):
    """Where mail about a trip goes: its contacts, else the club, else an organiser."""
    rows = tx.all(
        "SELECT m.email FROM contacts c JOIN members m ON m.id = c.member_id"
        " WHERE c.trip_id = ? AND m.active AND m.organiser ORDER BY m.id", trip_id)
    if rows:
        return [row["email"] for row in rows]
    if tx.config.club_contact:
        return [tx.config.club_contact]
    first = tx.one("SELECT email FROM members WHERE active AND organiser ORDER BY id LIMIT 1")
    return [first["email"]] if first else []
