"""The rules for places and the waiting list.

A booking takes one place, or two with a guest, and the two never split. Waiting is first
come, first served; someone who needs more places than are free is passed over but keeps
their turn. Freed places are handed out by settle(); in the late window they are offered
to everyone waiting instead, and the first to accept gets them.
"""
from datetime import timedelta

from . import mail
from .clock import parse, stamp
from .db import every, one
from .errors import conflict


def size(booking):
    return 2 if booking["guest_name"] else 1


def get_booking(ctx, trip_id, member_id):
    return one(ctx.db, "SELECT * FROM bookings WHERE trip_id = ? AND member_id = ?", trip_id, member_id)


def listed(ctx, trip_id, status):
    return every(ctx.db,
                 "SELECT b.*, m.name, m.phone FROM bookings b JOIN members m ON m.id = b.member_id "
                 "WHERE b.trip_id = ? AND b.status = ? ORDER BY b.seq", trip_id, status)


def places_taken(ctx, trip_id):
    return sum(size(b) for b in listed(ctx, trip_id, "going"))


def free_places(ctx, trip):
    return trip["places"] - places_taken(ctx, trip["id"])  # negative when over-full


def has_started(ctx, trip):
    return trip["starts_at"] <= stamp(ctx.now)


def in_late_window(ctx, trip):
    return ctx.now >= parse(trip["starts_at"]) - timedelta(hours=ctx.config.late_window_hours)


def is_open(ctx, trip):
    return not trip["cancelled"] and not has_started(ctx, trip)


def require_open(ctx, trip):
    if has_started(ctx, trip):
        raise conflict("trip_started", "This trip has already started.")
    if trip["cancelled"]:
        raise conflict("trip_cancelled", "This trip has been cancelled.")


def offered(ctx, trip, booking):
    """Can this waiting member accept a place now?"""
    return (booking is not None and booking["status"] == "waiting" and is_open(ctx, trip)
            and in_late_window(ctx, trip) and size(booking) <= free_places(ctx, trip))


def status_of(ctx, trip_id, member_id):
    booking = get_booking(ctx, trip_id, member_id)
    if not booking:
        return {"status": "none"}
    if booking["status"] == "going":
        return {"status": "going"}
    ahead = one(ctx.db, "SELECT COUNT(*) AS n FROM bookings WHERE trip_id = ? AND status = 'waiting' "
                        "AND seq <= ?", trip_id, booking["seq"])["n"]
    return {"status": "waiting", "position": ahead}


def settle(ctx, trip_id):
    """After any change, hand out or offer whatever is free."""
    trip = one(ctx.db, "SELECT * FROM trips WHERE id = ?", trip_id)
    if not is_open(ctx, trip):
        return
    late = in_late_window(ctx, trip)
    free = free_places(ctx, trip)
    for booking in listed(ctx, trip_id, "waiting"):
        fits = size(booking) <= free
        if fits and not late:
            _set(ctx, booking, status="going", offer_sent=0)
            take_places(ctx, trip_id, size(booking))
            free -= size(booking)
            mail.about_trip(ctx, "promoted", trip, booking["member_id"])
        elif fits and late and not booking["offer_sent"]:
            _set(ctx, booking, offer_sent=1)
            mail.about_trip(ctx, "offer", trip, booking["member_id"])
        elif booking["offer_sent"] and not (fits and late):
            _set(ctx, booking, offer_sent=0)  # the offer has gone; tell them again next time


def _set(ctx, booking, **changes):
    columns = ", ".join(f"{name} = ?" for name in changes)  # names come from this module only
    ctx.db.execute(f"UPDATE bookings SET {columns} WHERE trip_id = ? AND member_id = ?",
                   (*changes.values(), booking["trip_id"], booking["member_id"]))


def take_places(ctx, trip_id, count):
    """Note places being filled; True if any of them had been given up by someone."""
    freed = one(ctx.db, "SELECT places_freed FROM trips WHERE id = ?", trip_id)["places_freed"]
    ctx.db.execute("UPDATE trips SET places_freed = ? WHERE id = ?", (max(freed - count, 0), trip_id))
    return freed > 0


def _free_up(ctx, trip_id, count):
    ctx.db.execute("UPDATE trips SET places_freed = places_freed + ? WHERE id = ?", (count, trip_id))


def _took_late(ctx, trip, member_id, count):
    if take_places(ctx, trip["id"], count) and in_late_window(ctx, trip):
        mail.notify_contacts(ctx, trip, member_id, "took a freed place")


def sign_up(ctx, actor, trip, member_id, guest_name):
    require_open(ctx, trip)
    booking = get_booking(ctx, trip["id"], member_id)
    if guest_name and ctx.config.guest_limit < 1 and not (booking and booking["guest_name"] == guest_name):
        raise conflict("guest_limit", "Guests cannot be brought at the moment.")
    if booking:
        if guest_name:
            _add_guest(ctx, actor, trip, booking, guest_name)
        return status_of(ctx, trip["id"], member_id)

    needed = 2 if guest_name else 1
    free = free_places(ctx, trip)
    # Nobody jumps ahead of someone waiting who could use what is free.
    queue_first = any(size(b) <= free for b in listed(ctx, trip["id"], "waiting"))
    status = "going" if needed <= free and not queue_first else "waiting"
    ctx.db.execute(
        "INSERT INTO bookings (trip_id, member_id, status, guest_name, seq) VALUES "
        "(?, ?, ?, ?, (SELECT COALESCE(MAX(seq), 0) + 1 FROM bookings))",
        (trip["id"], member_id, status, guest_name or None))
    ctx.record(actor, "signup", member_id, trip["id"])
    if guest_name:
        ctx.record(actor, "guest_added", member_id, trip["id"])
    mail.about_trip(ctx, "signup" if status == "going" else "waiting", trip, member_id)
    if status == "going":
        _took_late(ctx, trip, member_id, needed)
    settle(ctx, trip["id"])
    return status_of(ctx, trip["id"], member_id)


def _add_guest(ctx, actor, trip, booking, guest_name):
    if booking["guest_name"]:
        if booking["guest_name"] == guest_name:
            return  # the same request twice
        raise conflict("guest_limit", "Only one guest can be brought on a trip.")
    going = booking["status"] == "going"
    if going:
        free = free_places(ctx, trip)
        if free < 1 or any(size(b) <= free for b in listed(ctx, trip["id"], "waiting")):
            raise conflict("trip_full", "There is no free place for a guest. Your own booking is unchanged.")
    _set(ctx, booking, guest_name=guest_name)
    ctx.record(actor, "guest_added", booking["member_id"], trip["id"])
    mail.about_trip(ctx, "guest", trip, booking["member_id"])
    if going:
        _took_late(ctx, trip, booking["member_id"], 1)
    settle(ctx, trip["id"])


def remove_guest(ctx, actor, trip, member_id):
    require_open(ctx, trip)
    booking = get_booking(ctx, trip["id"], member_id)
    if booking and booking["guest_name"]:
        _set(ctx, booking, guest_name=None)
        if booking["status"] == "going":
            _free_up(ctx, trip["id"], 1)
        ctx.record(actor, "guest_removed", member_id, trip["id"])
        mail.about_trip(ctx, "guest", trip, member_id)
        settle(ctx, trip["id"])
    return status_of(ctx, trip["id"], member_id)


def drop_out(ctx, actor, trip, member_id, tell_member=True):
    require_open(ctx, trip)
    booking = get_booking(ctx, trip["id"], member_id)
    if booking:  # dropping out twice is not an error
        ctx.db.execute("DELETE FROM bookings WHERE trip_id = ? AND member_id = ?", (trip["id"], member_id))
        ctx.record(actor, "dropout", member_id, trip["id"])
        if tell_member:
            mail.about_trip(ctx, "dropout", trip, member_id)
        if booking["status"] == "going":
            _free_up(ctx, trip["id"], size(booking))
            if in_late_window(ctx, trip):
                mail.notify_contacts(ctx, trip, member_id, "dropped out")
        settle(ctx, trip["id"])
    return {"status": "none"}


def accept(ctx, actor, trip, member_id):
    require_open(ctx, trip)
    booking = get_booking(ctx, trip["id"], member_id)
    if booking and booking["status"] == "going":
        return {"status": "going"}
    if not offered(ctx, trip, booking):
        raise conflict("place_gone", "Sorry, there is no place to accept. It may have gone already. "
                                     "If you were on the waiting list, you still are.")
    _set(ctx, booking, status="going", offer_sent=0)
    ctx.record(actor, "accept", member_id, trip["id"])
    mail.about_trip(ctx, "promoted", trip, member_id)
    take_places(ctx, trip["id"], size(booking))
    mail.notify_contacts(ctx, trip, member_id, "took a freed place")
    settle(ctx, trip["id"])
    return {"status": "going"}
