"""Signing up, dropping out, the waiting list, and who gets a freed place.

First come, first served. A booking is one place, or two with a guest, and a guest
never waits or goes without the member.

  * Normally a freed place goes straight to the first booking on the waiting list
    that fits in it. A pair that does not fit keeps its turn.
  * In the last `late_window_hours` nothing moves by itself: everyone waiting is
    emailed, and the first of them to accept gets the place. Until then it is held
    for them, so a new sign-up cannot take it.
  * Once a trip starts, nothing changes any more.
"""

from datetime import timedelta

from . import mail
from .config import parse_time
from .errors import Refused
from .fields import text


def size(booking):
    return 2 if booking["guest_name"] else 1


def find_trip(ctx, trip_id):
    row = None
    if type(trip_id) is int and 0 < trip_id < 2**63:
        row = ctx.one("SELECT * FROM trips WHERE id = ?", trip_id)
    if row is None:
        raise Refused(404, "There is no such trip")
    return row


def find_open_trip(ctx, trip_id):
    """A trip that can still be changed."""
    trip = find_trip(ctx, trip_id)
    if trip["cancelled"]:
        raise Refused(409, "This trip has been cancelled")
    if has_started(ctx, trip):
        raise Refused(409, "This trip has started, so bookings can no longer change")
    return trip


def has_started(ctx, trip):
    return parse_time(trip["starts_at"]) <= ctx.now


def in_late_window(ctx, trip):
    window = timedelta(hours=ctx.config.late_window_hours)
    return parse_time(trip["starts_at"]) - ctx.now <= window


def places_taken(ctx, trip_id):
    return ctx.one(
        "SELECT COALESCE(SUM(1 + (guest_name IS NOT NULL)), 0) FROM bookings "
        "WHERE trip_id = ? AND status = 'going'",
        trip_id,
    )[0]


def free_places(ctx, trip):
    """Negative when an organiser has reduced the places below the number going."""
    return trip["places"] - places_taken(ctx, trip["id"])


def bookings_for(ctx, trip_id, status):
    """Bookings in sign-up order, each with the member's details."""
    return ctx.all(
        "SELECT b.*, m.name, m.phone, m.email FROM bookings b JOIN members m ON m.id = b.member_id "
        "WHERE b.trip_id = ? AND b.status = ? ORDER BY b.id",
        trip_id, status,
    )


def booking_of(ctx, trip_id, member_id):
    return ctx.one(
        "SELECT * FROM bookings WHERE trip_id = ? AND member_id = ?", trip_id, member_id
    )


def position_of(ctx, booking):
    """Place in the waiting list, counting from 1."""
    return ctx.one(
        "SELECT COUNT(*) FROM bookings WHERE trip_id = ? AND status = 'waiting' AND id <= ?",
        booking["trip_id"], booking["id"],
    )[0]


def _is_held(ctx, trip, free):
    """Whether the free places are reserved for people offered them."""
    return in_late_window(ctx, trip) and any(
        b["offered"] and size(b) <= free for b in bookings_for(ctx, trip["id"], "waiting")
    )


def settle(ctx, trip_id, place_freed=False):
    """Deal with any free places. Call after anything that might let someone waiting in."""
    trip = find_trip(ctx, trip_id)
    free = free_places(ctx, trip)
    if trip["cancelled"] or has_started(ctx, trip) or free <= 0:
        return
    waiting = bookings_for(ctx, trip_id, "waiting")

    if not in_late_window(ctx, trip):
        for booking in waiting:
            if size(booking) <= free:
                free -= size(booking)
                ctx.run("UPDATE bookings SET status = 'going' WHERE id = ?", booking["id"])
                mail.promoted(ctx, booking, trip, booking["guest_name"])
        return

    # A newly freed place is announced to everyone. Otherwise, only speak up if
    # nobody already told can use what is free but someone not yet told can.
    if place_freed:
        tell = waiting
    elif not _is_held(ctx, trip, free) and any(size(b) <= free for b in waiting):
        tell = [b for b in waiting if not b["offered"]]
    else:
        tell = []
    for booking in tell:
        ctx.run("UPDATE bookings SET offered = 1 WHERE id = ?", booking["id"])
        mail.offer(ctx, booking, trip, booking["guest_name"])


def _who(ctx, actor, body):
    """The member a request is about: yourself, or for organisers whoever is named."""
    member_id = body.get("member_id")
    if member_id is None or (type(member_id) is int and member_id == actor["id"]):
        return actor
    if not actor["organiser"]:
        raise Refused(403, "Only an organiser can do this for someone else")
    return ctx.member(member_id)


def _result(ctx, booking):
    if booking["status"] == "going":
        return {"status": "going"}
    return {"status": "waiting", "position": position_of(ctx, booking)}


def _tell_if_on_behalf(ctx, actor, member, trip):
    if actor["id"] == member["id"]:
        return
    booking = booking_of(ctx, trip["id"], member["id"])
    position = position_of(ctx, booking) if booking["status"] == "waiting" else None
    mail.booked_for_you(ctx, member, trip, booking["status"], booking["guest_name"], position)


def sign_up(ctx, actor, trip_id, body):
    """Sign up, or (if already booked) add, rename or remove a guest.

    `guest_name` left out keeps the booking as it is; null or "" removes the guest.
    """
    trip = find_open_trip(ctx, trip_id)
    member = _who(ctx, actor, body)
    guest = body.get("guest_name")
    if guest is not None:
        guest = text(guest, "guest_name", required=False, max_length=100) or None
    booking = booking_of(ctx, trip_id, member["id"])
    free = free_places(ctx, trip)

    if booking is None:
        need = 2 if guest else 1
        held = _is_held(ctx, trip, free)
        if need == 2 and free == 1 and not held:
            raise Refused(
                409,
                "There is only one place left, so there is no room for a guest. "
                "You can sign up without one",
            )
        status = "going" if need <= free and not held else "waiting"
        ctx.run(
            "INSERT INTO bookings (trip_id, member_id, status, guest_name) VALUES (?, ?, ?, ?)",
            trip_id, member["id"], status, guest,
        )
        _tell_if_on_behalf(ctx, actor, member, trip)
        settle(ctx, trip_id)

    elif "guest_name" in body and guest != booking["guest_name"]:
        adding = guest and not booking["guest_name"]
        removing = booking["guest_name"] and not guest
        if adding:
            if booking["status"] == "going":
                no_room = free < 1 or _is_held(ctx, trip, free)
            else:
                no_room = free < 2
            if no_room:
                raise Refused(409, "There is no room for a guest. Your booking is unchanged")
        ctx.run("UPDATE bookings SET guest_name = ? WHERE id = ?", guest, booking["id"])
        _tell_if_on_behalf(ctx, actor, member, trip)
        settle(ctx, trip_id, place_freed=bool(removing and booking["status"] == "going"))

    return _result(ctx, booking_of(ctx, trip_id, member["id"]))


def drop_out(ctx, actor, trip_id, body):
    trip = find_trip(ctx, trip_id)
    if trip["cancelled"]:
        raise Refused(409, "This trip has been cancelled")
    if has_started(ctx, trip):
        raise Refused(409, "The trip has started, so you can no longer drop out")
    member = _who(ctx, actor, body)
    booking = booking_of(ctx, trip_id, member["id"])
    if booking is None:
        raise Refused(409, "Not signed up for this trip")
    ctx.run("DELETE FROM bookings WHERE id = ?", booking["id"])
    if actor["id"] != member["id"]:
        mail.dropped_for_you(ctx, member, trip)
    settle(ctx, trip_id, place_freed=booking["status"] == "going")


def accept(ctx, actor, trip_id, body):
    """Take a place offered to the waiting list close to the trip."""
    trip = find_open_trip(ctx, trip_id)
    member = _who(ctx, actor, body)
    booking = booking_of(ctx, trip_id, member["id"])
    if booking is None:
        raise Refused(409, "Not on the waiting list for this trip")
    if booking["status"] == "waiting":
        free = free_places(ctx, trip)
        if size(booking) > free:
            raise Refused(409, "Sorry, there is no free place for this booking to take")
        if not booking["offered"] and _is_held(ctx, trip, free):
            raise Refused(409, "That place is being offered to people who were already waiting")
        ctx.run("UPDATE bookings SET status = 'going' WHERE id = ?", booking["id"])
        _tell_if_on_behalf(ctx, actor, member, trip)
    return {"status": "going"}


def can_accept(ctx, trip, booking):
    if booking["status"] != "waiting" or trip["cancelled"] or has_started(ctx, trip):
        return False
    free = free_places(ctx, trip)
    return size(booking) <= free and bool(booking["offered"] or not _is_held(ctx, trip, free))


def release_all(ctx, member_id):
    """Take a departing member off every trip that has not started."""
    rows = ctx.all(
        "SELECT b.id, b.trip_id, b.status FROM bookings b JOIN trips t ON t.id = b.trip_id "
        "WHERE b.member_id = ? AND t.starts_at > ?",
        member_id, ctx.now_text,
    )
    for row in rows:
        ctx.run("DELETE FROM bookings WHERE id = ?", row["id"])
        settle(ctx, row["trip_id"], place_freed=row["status"] == "going")
