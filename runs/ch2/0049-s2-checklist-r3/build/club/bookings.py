"""Sign-ups, drop-outs and the waiting list.

A booking is a member, plus at most one guest, and is either going or waiting.
A pair is never split: if only one place is free they keep their turn and the
next person who needs one place gets it.

Until `late_window_hours` before the trip, free places go to the waiting list
automatically. After that, everyone waiting is emailed and the first to accept
gets the place.
"""
from datetime import timedelta

from . import clock, fields, mail, members
from .errors import Refused


def size(booking):
    return 2 if booking["guest_name"] else 1


def places_taken(tx, trip_id):
    return tx.one("SELECT COALESCE(SUM(1 + (guest_name IS NOT NULL)), 0) AS n FROM bookings "
                  "WHERE trip_id = ? AND status = 'going'", trip_id)["n"]


def free_places(tx, trip):
    """Negative when an organiser has cut places below the number going."""
    return trip["places"] - places_taken(tx, trip["id"])


def waiting_list(tx, trip_id):
    return tx.all("SELECT * FROM bookings WHERE trip_id = ? AND status = 'waiting' ORDER BY id", trip_id)


def find(tx, trip_id, member_id):
    return tx.one("SELECT * FROM bookings WHERE trip_id = ? AND member_id = ?", trip_id, member_id)


def position(tx, booking):
    return tx.one("SELECT COUNT(*) AS n FROM bookings WHERE trip_id = ? AND status = 'waiting' AND id <= ?",
                  booking["trip_id"], booking["id"])["n"]


def has_started(tx, trip):
    return clock.parse(trip["starts_at"]) <= tx.now


def in_late_window(tx, trip):
    return tx.now >= clock.parse(trip["starts_at"]) - timedelta(hours=tx.config.late_window_hours)


def require_open(tx, trip):
    if trip["cancelled"]:
        raise Refused("This trip has been cancelled.")
    if has_started(tx, trip):
        raise Refused("This trip has already started.")


def rebalance(tx, trip, freed):
    """Call after anything that may let someone off the waiting list.

    `freed` says places have just been released, which is when people are
    told about a late free place.
    """
    if trip["cancelled"] or has_started(tx, trip):
        return
    free = free_places(tx, trip)
    if in_late_window(tx, trip):
        waiting = waiting_list(tx, trip["id"])
        fitting = [b for b in waiting if size(b) <= free]
        # Everyone who was told may since have left, stranding a later joiner.
        stranded = bool(fitting) and not any(b["offered"] for b in fitting)
        if free > 0 and (freed or stranded):
            for booking in waiting:
                tx.run("UPDATE bookings SET offered = 1 WHERE id = ?", booking["id"])
                mail.place_offered(tx, members.get(tx, booking["member_id"]), trip, booking["guest_name"], free)
        return
    for booking in waiting_list(tx, trip["id"]):
        if size(booking) <= free:
            tx.run("UPDATE bookings SET status = 'going' WHERE id = ?", booking["id"])
            free -= size(booking)
            mail.moved_up(tx, members.get(tx, booking["member_id"]), trip, booking["guest_name"])


def _room_for(tx, trip, needed):
    """Whether someone not already waiting may take `needed` places now.

    Free places that someone waiting could use are kept for the waiting list.
    """
    free = free_places(tx, trip)
    return needed <= free and not any(size(b) <= free for b in waiting_list(tx, trip["id"]))


def _status(tx, booking):
    if booking["status"] == "going":
        return {"status": "going"}
    return {"status": "waiting", "position": position(tx, booking)}


def _subject(tx, actor, body):
    """Who the request is about. Organisers may act for others with `member_id`."""
    if body.get("member_id") is None:
        return actor
    member_id = fields.whole_number(body["member_id"], "member_id", maximum=2**62)
    if member_id != actor["id"] and not actor["organiser"]:
        raise Refused("Only an organiser can do that for someone else.", 403)
    return members.get_active(tx, member_id)


def sign_up(tx, actor, trip, body):
    """Sign up, or (when already signed up) add a guest."""
    member = _subject(tx, actor, body)
    require_open(tx, trip)
    guest = fields.text(body, "guest_name", max_length=100) if body.get("guest_name") is not None else None
    booking = find(tx, trip["id"], member["id"])
    if booking:
        return _add_guest(tx, trip, member, booking, guest)

    status = "going" if _room_for(tx, trip, 2 if guest else 1) else "waiting"
    tx.run("INSERT INTO bookings (trip_id, member_id, status, guest_name) VALUES (?, ?, ?, ?)",
           trip["id"], member["id"], status, guest)
    result = _status(tx, find(tx, trip["id"], member["id"]))
    mail.booked(tx, member, trip, status, result.get("position"), guest)
    return result


def _add_guest(tx, trip, member, booking, guest):
    if guest is None:
        raise Refused("Already signed up for this trip.")
    if booking["guest_name"]:
        raise Refused("Only one guest per trip.")
    # A guest never waits alone: without a free place, nothing changes.
    has_room = _room_for(tx, trip, 1) if booking["status"] == "going" else free_places(tx, trip) > 0
    if not has_room:
        raise Refused("The trip is full, so a guest can't be added. The booking is unchanged.")
    tx.run("UPDATE bookings SET guest_name = ? WHERE id = ?", guest, booking["id"])
    result = _status(tx, find(tx, trip["id"], member["id"]))
    mail.booked(tx, member, trip, result["status"], result.get("position"), guest)
    return result


def accept(tx, actor, trip, body):
    """Take a late free place. First come, first served."""
    member = _subject(tx, actor, body)
    require_open(tx, trip)
    booking = find(tx, trip["id"], member["id"])
    if not booking or booking["status"] != "waiting":
        raise Refused("Only someone on the waiting list can accept a place.")
    if not in_late_window(tx, trip):
        raise Refused("Places are still given out automatically, in waiting-list order.")
    if size(booking) > free_places(tx, trip):
        raise Refused("Sorry, there isn't room: the place may already have been taken.")
    if not booking["offered"]:
        raise Refused("That place is being offered to people who were already waiting.")
    tx.run("UPDATE bookings SET status = 'going' WHERE id = ?", booking["id"])
    mail.moved_up(tx, member, trip, booking["guest_name"])
    return {"status": "going"}


def drop_out(tx, actor, trip, body):
    """Drop out, or with `"guest": true` remove only the guest."""
    member = _subject(tx, actor, body)
    require_open(tx, trip)
    guest_only = fields.boolean(body, "guest")
    booking = find(tx, trip["id"], member["id"])
    if not booking:
        raise Refused("Not signed up for this trip.")
    freed = booking["status"] == "going"
    if guest_only:
        if not booking["guest_name"]:
            raise Refused("There is no guest on this booking.")
        tx.run("UPDATE bookings SET guest_name = NULL WHERE id = ?", booking["id"])
        mail.guest_removed(tx, member, trip, booking["guest_name"])
    else:
        tx.run("DELETE FROM bookings WHERE id = ?", booking["id"])
        mail.dropped_out(tx, member, trip)
        if freed and member["id"] == actor["id"] and in_late_window(tx, trip):
            _tell_contacts(tx, trip, member, booking["guest_name"])
    rebalance(tx, trip, freed)
    return {}


def _tell_contacts(tx, trip, member, guest_name):
    for contact in tx.all("SELECT m.* FROM contacts c JOIN members m ON m.id = c.member_id "
                          "WHERE c.trip_id = ? AND m.id != ?", trip["id"], member["id"]):
        mail.late_dropout(tx, contact, trip, member, guest_name)


def release_all(tx, member_id):
    """Give up a departing member's bookings on trips that haven't started."""
    rows = tx.all("SELECT t.*, b.id AS booking_id, b.status FROM bookings b JOIN trips t ON t.id = b.trip_id "
                  "WHERE b.member_id = ? AND t.starts_at > ?", member_id, clock.stamp(tx.now))
    for row in rows:
        tx.run("DELETE FROM bookings WHERE id = ?", row["booking_id"])
        trip = tx.one("SELECT * FROM trips WHERE id = ?", row["id"])
        rebalance(tx, trip, freed=row["status"] == "going")
