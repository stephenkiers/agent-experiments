"""Signing up, accepting an offered place and dropping out.

Members act for themselves; organisers may send member_id to act for someone.
"""
from . import rules, validate
from .errors import Refused


def _open_trip(ctx, trip_id):
    """The trip and the member concerned, if bookings can still change."""
    trip = ctx.trip(trip_id)
    member_id = ctx.body.get("member_id", ctx.user["id"])
    if member_id != ctx.user["id"] and not ctx.user["organiser"]:
        raise Refused(403, "only an organiser can do that for someone else")
    member = ctx.member(member_id)
    if trip["cancelled"]:
        raise Refused(409, "this trip is cancelled")
    if rules.started(trip, ctx.now):
        raise Refused(409, "this trip has already started")
    return trip, member


def _status(ctx, booking):
    if booking["status"] == "waiting":
        return {"status": "waiting", "position": rules.position(ctx.db, booking)}
    return {"status": "going"}


def _confirm(ctx, trip, member, booking):
    """Email the member where they stand, then settle the trip."""
    note = ""
    if (booking["status"] == "waiting"
            and rules.in_last_hours(trip, ctx.now, ctx.config.late_window_hours)
            and rules.size(booking) <= rules.free_places(ctx.db, trip)):
        note = rules.ACCEPT_NOTE  # nobody will be moved up automatically now
    ctx.mailer.booking(member, trip, booking, member["id"] != ctx.user["id"], note)
    ctx.settle(trip["id"])
    return 200, _status(ctx, rules.booking_of(ctx.db, trip["id"], member["id"]))


def signup(ctx, trip_id):
    trip, member = _open_trip(ctx, trip_id)
    guest = ctx.body.get("guest_name")
    if guest is not None:
        guest = validate.text(guest, "guest_name", required=False) or None
    booking = rules.booking_of(ctx.db, trip_id, member["id"])
    if booking:
        _change_guest(ctx, trip, booking, guest)
    else:
        seats = 2 if guest else 1
        status = "going" if rules.can_take(ctx.db, trip, seats) else "waiting"
        ctx.db.execute(
            "INSERT INTO bookings (trip_id, member_id, status, guest_name) "
            "VALUES (?, ?, ?, ?)", (trip_id, member["id"], status, guest))
    return _confirm(ctx, trip, member,
                    rules.booking_of(ctx.db, trip_id, member["id"]))


def _change_guest(ctx, trip, booking, guest):
    """Add, rename or (with an empty guest_name) remove the guest."""
    if "guest_name" not in ctx.body or guest == booking["guest_name"]:
        raise Refused(409, "already signed up for this trip")
    adding = guest and not booking["guest_name"]
    # A waiting member's guest simply waits with them. A member with a place
    # needs a second one now, because a guest never waits alone.
    if adding and booking["status"] == "going" and not rules.can_take(ctx.db, trip, 1):
        raise Refused(409, "there is no free place for a guest; "
                           "your own booking has not changed")
    ctx.db.execute("UPDATE bookings SET guest_name = ? WHERE id = ?",
                   (guest, booking["id"]))


def accept(ctx, trip_id):
    trip, member = _open_trip(ctx, trip_id)
    booking = rules.booking_of(ctx.db, trip_id, member["id"])
    if booking is None or booking["status"] != "waiting":
        raise Refused(409, "not on the waiting list for this trip")
    if rules.size(booking) > rules.free_places(ctx.db, trip):
        raise Refused(409, "sorry, there is no free place; "
                           "you are still on the waiting list")
    ctx.db.execute("UPDATE bookings SET status = 'going' WHERE id = ?", (booking["id"],))
    return _confirm(ctx, trip, member,
                    rules.booking_of(ctx.db, trip_id, member["id"]))


def dropout(ctx, trip_id):
    trip, member = _open_trip(ctx, trip_id)
    booking = rules.booking_of(ctx.db, trip_id, member["id"])
    if booking is None:
        raise Refused(409, "not signed up for this trip")
    ctx.db.execute("DELETE FROM bookings WHERE id = ?", (booking["id"],))
    ctx.mailer.dropped(member, trip, member["id"] != ctx.user["id"])
    ctx.settle(trip_id)
    return 200, {}
