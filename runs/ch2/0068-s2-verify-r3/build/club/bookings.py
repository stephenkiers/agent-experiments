"""Sign-ups, drop-outs and the waiting list.

A booking is a member and, optionally, one guest; it needs one place or two and is
never split. Places are given out in queue order, skipping a booking too big for what
is free (it keeps its turn). In the last `late_window_hours` nobody is moved up:
everyone waiting is told a place is free and the first to accept gets it.
"""

from . import mail, validate
from .clock import HOUR
from .errors import Refused


def size(booking):
    return 2 if booking["guest_name"] else 1


def places_taken(ctx, trip_id):
    return ctx.db.execute(
        "SELECT COALESCE(SUM(1 + (guest_name IS NOT NULL)), 0) FROM bookings WHERE trip_id = ? AND status = 'going'",
        (trip_id,),
    ).fetchone()[0]


def free_places(ctx, trip):
    """Negative if an organiser has cut the places below the number going."""
    return trip["places"] - places_taken(ctx, trip["id"])


def on_trip(ctx, trip_id, status):
    """The bookings with this status, in queue order, with the member's details."""
    return ctx.db.execute(
        "SELECT b.*, m.email, m.name, m.phone FROM bookings b JOIN members m ON m.id = b.member_id "
        "WHERE b.trip_id = ? AND b.status = ? ORDER BY b.id",
        (trip_id, status),
    ).fetchall()


def find(ctx, trip_id, member_id):
    return ctx.db.execute(
        "SELECT * FROM bookings WHERE trip_id = ? AND member_id = ?", (trip_id, member_id)
    ).fetchone()


def state(ctx, booking):
    """What the member is told about their own booking."""
    if booking["status"] == "going":
        result = {"status": "going"}
    else:
        ahead = ctx.db.execute(
            "SELECT COUNT(*) FROM bookings WHERE trip_id = ? AND status = 'waiting' AND id < ?",
            (booking["trip_id"], booking["id"]),
        ).fetchone()[0]
        result = {"status": "waiting", "position": ahead + 1}
    if booking["guest_name"]:
        result["guest_name"] = booking["guest_name"]
    return result


def _check_open(ctx, trip):
    if trip["cancelled"]:
        raise Refused(409, "This trip has been cancelled")
    if trip["starts_at"] <= ctx.now:
        raise Refused(409, "This trip has already started")


def _wanted_by_waiting(ctx, trip, free):
    """Is there someone on the waiting list who could use the free places?"""
    return any(size(b) <= free for b in on_trip(ctx, trip["id"], "waiting"))


def _give_place(ctx, booking_id):
    ctx.db.execute("UPDATE bookings SET status = 'going' WHERE id = ?", (booking_id,))


def settle(ctx, trip, free_before):
    """After any change that may have freed places, pass them to the waiting list.

    `free_before` is the number of free places before the change.
    """
    if trip["cancelled"] or trip["starts_at"] <= ctx.now:
        return
    free = free_places(ctx, trip)
    late = ctx.now >= trip["starts_at"] - ctx.config.late_window_hours * HOUR
    waiting = on_trip(ctx, trip["id"], "waiting")
    if late:
        if free > max(free_before, 0):  # something new to offer
            for booking in waiting:
                _offer(ctx, booking, trip, size(booking), free)
        return
    for booking in waiting:
        if size(booking) <= free:
            _give_place(ctx, booking["id"])
            free -= size(booking)
            mail.about_trip(
                ctx, booking, trip, "promoted", "You have a place",
                "A place has come free and it is yours. You are now going. If you can't come, please drop out.",
            )


def _offer(ctx, member, trip, needed, free):
    message = (
        "A place has come free close to the trip. Everyone waiting has been told, and the first to accept "
        "gets it. Log in to accept."
    )
    if needed > free:
        message += (
            "\n\nYou and your guest need two places and there is only one, so you can't accept it together. "
            "You keep your turn. To take it on your own, remove your guest first."
        )
    mail.about_trip(ctx, member, trip, "offer", "A place is free", message)


def sign_up(ctx, trip, member, body, by_organiser):
    """Sign a member up, or change the guest on their existing booking.

    `guest_name` adds or renames a guest; sending it as null or "" removes the guest;
    leaving it out changes nothing.
    """
    _check_open(ctx, trip)
    guest = None
    if body.get("guest_name") is not None:
        guest = validate.text(body, "guest_name", required=False, limit=100) or None
    booking = find(ctx, trip["id"], member["id"])
    if booking is None:
        return _new_booking(ctx, trip, member, guest, by_organiser)
    if "guest_name" in body and guest != booking["guest_name"]:
        _change_guest(ctx, trip, member, booking, guest, by_organiser)
    return state(ctx, find(ctx, trip["id"], member["id"]))


def _new_booking(ctx, trip, member, guest, by_organiser):
    needed = 2 if guest else 1
    free = free_places(ctx, trip)
    # A newcomer must not take a place that people already waiting have been offered.
    going = needed <= free and not _wanted_by_waiting(ctx, trip, free)
    ctx.db.execute(
        "INSERT INTO bookings (trip_id, member_id, status, guest_name) VALUES (?, ?, ?, ?)",
        (trip["id"], member["id"], "going" if going else "waiting", guest),
    )
    result = state(ctx, find(ctx, trip["id"], member["id"]))
    who = "An organiser has signed you up" if by_organiser else "You have signed up"
    with_guest = f", with your guest {guest}" if guest else ""
    if going:
        mail.about_trip(ctx, member, trip, "signup", "You're going", f"{who}{with_guest}. You have a place.")
    else:
        mail.about_trip(
            ctx, member, trip, "waiting", "You're on the waiting list",
            f"{who}{with_guest}. There is no place for you yet: you are number {result['position']} "
            "on the waiting list. We will email you if that changes.",
        )
        if needed <= free:
            _offer(ctx, member, trip, needed, free)
    return result


def _change_guest(ctx, trip, member, booking, guest, by_organiser):
    free = free_places(ctx, trip)
    if guest and not booking["guest_name"]:
        # A guest never waits alone, so there must be room now or nothing changes.
        if booking["status"] == "going":
            room = free >= 1 and not _wanted_by_waiting(ctx, trip, free)
        else:
            room = free >= 2
        if not room:
            raise Refused(409, "There is no room for a guest on this trip. Your own booking is unchanged.")
    ctx.db.execute("UPDATE bookings SET guest_name = ? WHERE id = ?", (guest, booking["id"]))
    who = "An organiser has changed your booking." if by_organiser else "You have changed your booking."
    now_with = f"Your guest is {guest}." if guest else "You no longer have a guest."
    mail.about_trip(ctx, member, trip, "guest", "Your booking has changed", f"{who} {now_with}")
    settle(ctx, trip, free)
    # A waiting pair that has become one person may now be able to take a free place.
    updated = find(ctx, trip["id"], member["id"])
    if updated["status"] == "waiting" and size(booking) > free >= size(updated) and free_places(ctx, trip) <= free:
        _offer(ctx, member, trip, size(updated), free)


def drop_out(ctx, trip, member, by_organiser):
    _check_open(ctx, trip)
    booking = find(ctx, trip["id"], member["id"])
    if booking is None:
        raise Refused(409, "Not signed up for this trip")
    free = free_places(ctx, trip)
    ctx.db.execute("DELETE FROM bookings WHERE id = ?", (booking["id"],))
    who = "An organiser has taken you off this trip." if by_organiser else "You have dropped out."
    if booking["guest_name"]:
        who += f" This includes your guest {booking['guest_name']}."
    mail.about_trip(ctx, member, trip, "dropout", "You're no longer signed up", who)
    settle(ctx, trip, free)
    return {}


def accept(ctx, trip, member):
    """Take a place offered in the late window."""
    _check_open(ctx, trip)
    booking = find(ctx, trip["id"], member["id"])
    if booking is None:
        raise Refused(409, "Not on the waiting list for this trip")
    if booking["status"] == "waiting":
        if size(booking) > free_places(ctx, trip):
            raise Refused(409, "Sorry, there is no free place to accept. You are still on the waiting list.")
        _give_place(ctx, booking["id"])
        mail.about_trip(
            ctx, member, trip, "accepted", "You're going", "The free place has been accepted and is yours. See you there."
        )
    return state(ctx, find(ctx, trip["id"], member["id"]))


def release_all(ctx, member_id):
    """Free a departing member's places on trips that have not started."""
    trips = ctx.db.execute(
        "SELECT t.* FROM trips t JOIN bookings b ON b.trip_id = t.id WHERE b.member_id = ? AND t.starts_at > ?",
        (member_id, ctx.now),
    ).fetchall()
    for trip in trips:
        free = free_places(ctx, trip)
        ctx.db.execute("DELETE FROM bookings WHERE trip_id = ? AND member_id = ?", (trip["id"], member_id))
        settle(ctx, trip, free)
