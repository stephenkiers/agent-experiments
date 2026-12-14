"""Signing up, dropping out and accepting an offered place.

``actor`` is who is asking and ``member`` is whose booking it is; they differ
when an organiser acts for somebody who phoned.
"""
from . import mail, validate, waiting
from .errors import Refused


def open_trip(ctx, trip_id):
    """The trip, if bookings on it may still be changed."""
    trip = ctx.one("SELECT * FROM trips WHERE id = ?", trip_id)
    if trip is None:
        raise Refused("There is no such trip.", 404)
    if trip["cancelled"]:
        raise Refused("This trip has been cancelled.")
    if ctx.started(trip):
        raise Refused("This trip has already started.")
    return trip


def _booking(ctx, trip, member):
    return ctx.one("SELECT * FROM bookings WHERE trip_id = ? AND member_id = ?",
                   trip["id"], member["id"])


def status_of(ctx, trip_id, member_id):
    queue = [b["member_id"] for b in waiting.bookings(ctx, trip_id, "waiting")]
    if member_id in queue:
        return {"status": "waiting", "position": queue.index(member_id) + 1}
    return {"status": "going"}


def _tell(ctx, actor, member, trip, own_kind, other_kind, **fields):
    """Confirm a booking change to the member, saying if an organiser made it."""
    if actor["id"] == member["id"]:
        mail.queue(ctx, own_kind, member=member, trip=trip, **fields)
    else:
        mail.queue(ctx, other_kind, member=member, trip=trip,
                   organiser=actor["name"], **fields)


def _status_line(ctx, trip, member):
    state = status_of(ctx, trip["id"], member["id"])
    if state["status"] == "going":
        return "You have a place."
    return f"You are on the waiting list, number {state['position']}."


def _guest_name(ctx, body):
    name = body["guest_name"]
    if name is None or name == "":
        return None
    name = validate.one_line(name, "guest_name", 100)
    if not ctx.config.guests_per_member:
        raise Refused("Guests cannot be brought at the moment.")
    return name


def signup(ctx, actor, member, trip_id, body):
    """Join a trip, or change the guest on an existing booking.

    Without ``guest_name`` an existing booking is left alone; with null or an
    empty string the guest is removed.
    """
    trip = open_trip(ctx, trip_id)
    booking = _booking(ctx, trip, member)
    if booking:
        if "guest_name" in body:
            _change_guest(ctx, actor, member, trip, booking, _guest_name(ctx, body))
    else:
        guest = _guest_name(ctx, body) if "guest_name" in body else None
        needed = 1 if guest is None else 2
        status = "going" if waiting.has_room_for(ctx, trip, needed) else "waiting"
        ctx.run("INSERT INTO bookings (trip_id, member_id, guest_name, status)"
                " VALUES (?, ?, ?, ?)", trip["id"], member["id"], guest, status)
        _tell(ctx, actor, member, trip, f"signup_{status}", "organiser_added",
              guest_line=waiting.guest_line(guest),
              position=status_of(ctx, trip["id"], member["id"]).get("position", ""),
              status_line=_status_line(ctx, trip, member))
        ctx.log(actor, "signup", trip["id"], member["id"],
                status + (f", guest {guest}" if guest else ""))
    # Anyone owed a place by this change gets it before we report back.
    waiting.settle(ctx, trip)
    return status_of(ctx, trip["id"], member["id"])


def _change_guest(ctx, actor, member, trip, booking, guest):
    old = booking["guest_name"]
    if guest == old:
        return
    going = booking["status"] == "going"
    if old is None and going and not waiting.has_room_for(ctx, trip, 1):
        raise Refused("There is no free place for a guest. Your booking has not changed.")
    ctx.run("UPDATE bookings SET guest_name = ? WHERE id = ?", guest, booking["id"])
    if guest is None:
        ctx.run("UPDATE bookings SET offered = 0 WHERE id = ?", booking["id"])
        if going and ctx.in_late_window(trip):
            _tell_contacts_free(ctx, trip, f"{member['name']} is no longer bringing a guest.")
    # Without the guest they may now fit, so do that before saying where they stand.
    waiting.settle(ctx, trip)
    change = f"Your guest is now {guest}." if guest else "Your guest has been removed."
    _tell(ctx, actor, member, trip, "guest_changed", "organiser_guest_changed",
          change=change, status_line=_status_line(ctx, trip, member))
    ctx.log(actor, "guest_changed", trip["id"], member["id"],
            f"{old or 'no guest'} -> {guest or 'no guest'}")


def _tell_contacts_free(ctx, trip, what):
    mail.queue_to_contacts(ctx, "contacts_place_free", trip, what=what,
                           free=max(waiting.free_places(ctx, trip), 0))


def release(ctx, trip, member, booking, what):
    """Remove a booking, alerting the contacts if a place is given up late on."""
    ctx.run("DELETE FROM bookings WHERE id = ?", booking["id"])
    if booking["status"] == "going" and ctx.in_late_window(trip):
        _tell_contacts_free(ctx, trip, what)


def dropout(ctx, actor, member, trip_id):
    trip = open_trip(ctx, trip_id)
    booking = _booking(ctx, trip, member)
    if not booking:
        raise Refused(f"{member['name']} is not signed up for this trip.")
    release(ctx, trip, member, booking, f"{member['name']} has dropped out.")
    _tell(ctx, actor, member, trip, "dropout", "organiser_removed")
    ctx.log(actor, "dropout", trip["id"], member["id"], f"was {booking['status']}")


def accept(ctx, actor, member, trip_id):
    """Take a place that has been offered."""
    trip = open_trip(ctx, trip_id)
    booking = _booking(ctx, trip, member)
    if not booking:
        raise Refused("Only people on the waiting list can accept a place.")
    if booking["status"] == "going":
        return {"status": "going"}
    late = ctx.in_late_window(trip)
    free = waiting.free_places(ctx, trip)
    guest = booking["guest_name"]
    if booking["hold_until"]:
        # The place was offered to the member alone, so the guest comes off.
        guest = None
    elif not late or free < 1:
        raise Refused("There is no place on offer to you at the moment.")
    elif waiting.size(booking) > free:
        raise Refused("There is only one free place. Remove your guest before accepting;"
                      " until then you keep your spot on the waiting list.")
    ctx.run("UPDATE bookings SET status = 'going', guest_name = ?, hold_until = NULL"
            " WHERE id = ?", guest, booking["id"])
    _tell(ctx, actor, member, trip, "accepted", "organiser_accepted",
          guest_line=waiting.guest_line(guest))
    if late:
        mail.queue_to_contacts(ctx, "contacts_place_taken", trip,
                               what=f"{member['name']} has accepted a free place.",
                               free=max(waiting.free_places(ctx, trip), 0))
    dropped = booking["guest_name"] if guest is None else None
    ctx.log(actor, "accepted", trip["id"], member["id"],
            f"without guest {dropped}" if dropped else "")
    return {"status": "going"}
