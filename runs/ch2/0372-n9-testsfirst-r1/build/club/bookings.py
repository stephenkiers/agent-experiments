"""Signing up, dropping out, guests and accepting a place.

`member` is whose booking it is; `actor` is who is doing it (the same person,
or an organiser acting for them).
"""
from . import clock, fields, waitlist
from .errors import Refused


def open_trip(ctx, trip_id):
    """A trip that can still be changed."""
    trip = ctx.trip(trip_id)
    if trip is None:
        raise Refused(404, "There is no such trip.")
    if trip["cancelled"]:
        raise Refused(409, "This trip has been cancelled.")
    if ctx.started(trip):
        raise Refused(409, "This trip has already started.")
    return trip


def _existing(ctx, trip, member):
    booking = waitlist.booking_of(ctx, trip["id"], member["id"])
    if booking is None:
        raise Refused(409, "There is no booking on this trip to change.")
    return booking


def _status(ctx, trip_id, member_id):
    booking = waitlist.booking_of(ctx, trip_id, member_id)
    if booking is None:
        return {"status": "none"}
    if booking["status"] == "going":
        return {"status": "going"}
    return {"status": "waiting", "position": waitlist.position(ctx, booking)}


def tell_contacts_of_late_dropout(ctx, trip, member):
    """So that they can phone people, when a place is given up close to the trip."""
    if waitlist.in_late_window(ctx, trip):
        club = [ctx.config.club_contact] if ctx.config.club_contact else []
        for address in ctx.contact_emails(trip) or club:
            ctx.email(member, "late_dropout", trip, to=address)


def _refuse_if_closed(ctx, trip):
    """No more places can be asked for this close to the start."""
    hours = ctx.config.signup_closes_hours
    left = clock.parse(trip["starts_at"]) - ctx.now
    # Compared in seconds, as a huge setting would overflow a timedelta.
    if hours and left.total_seconds() < hours * 3600:
        raise Refused(409, "Sign-ups for this trip have closed.")


def sign_up(ctx, trip_id, actor, member, body):
    trip = open_trip(ctx, trip_id)
    guest = None
    if body.get("guest_name") is not None:
        guest = fields.line(body, "guest_name", "your guest's name", required=False) or None
    booking = waitlist.booking_of(ctx, trip_id, member["id"])

    if booking is None:
        _refuse_if_closed(ctx, trip)
        fits = waitlist.can_take_at_once(ctx, trip, 2 if guest else 1)
        limit = trip["reserve_limit"]
        if not fits and limit is not None and len(waitlist.waiting(ctx, trip_id)) >= limit:
            raise Refused(409, "Sorry, there is no place and the waiting list is full."
                          if limit else
                          "Sorry, there is no place and this trip has no waiting list.")
        ctx.run("INSERT INTO bookings (trip_id, member_id, status, guest_name) VALUES (?, ?, ?, ?)",
                trip_id, member["id"], "going" if fits else "waiting", guest)
        ctx.log("signup", actor["id"], member["id"], trip_id)
        status = _status(ctx, trip_id, member["id"])
        ctx.email(member, "signed_up" if fits else "waitlisted", trip,
                  guest_name=guest, position=status.get("position"))
    elif guest and guest != booking["guest_name"]:
        if booking["guest_name"] is None:
            _refuse_if_closed(ctx, trip)
            if booking["status"] == "going":
                room = waitlist.can_take_at_once(ctx, trip, 1)
            else:
                room = waitlist.unreserved(ctx, trip, not_counting=booking["id"]) >= 1
            if not room:
                raise Refused(409, "There isn't room for a guest on this trip, "
                                   "so your booking is unchanged.")
        ctx.run("UPDATE bookings SET guest_name = ? WHERE id = ?", guest, booking["id"])
        ctx.log("guest_add", actor["id"], member["id"], trip_id)
        ctx.email(member, "guest_changed", trip, guest_name=guest)

    waitlist.settle(ctx, trip_id)
    return _status(ctx, trip_id, member["id"])


def drop_out(ctx, trip_id, actor, member):
    trip = open_trip(ctx, trip_id)
    booking = _existing(ctx, trip, member)
    ctx.run("DELETE FROM bookings WHERE id = ?", booking["id"])
    ctx.log("dropout", actor["id"], member["id"], trip_id)
    ctx.email(member, "dropped_out", trip)
    if booking["status"] == "going":
        tell_contacts_of_late_dropout(ctx, trip, member)
    waitlist.settle(ctx, trip_id)
    return {"status": "none"}


def remove_guest(ctx, trip_id, actor, member):
    trip = open_trip(ctx, trip_id)
    booking = _existing(ctx, trip, member)
    if booking["guest_name"] is None:
        raise Refused(409, "There is no guest on this booking.")
    ctx.run("UPDATE bookings SET guest_name = NULL, offer_expires_at = NULL, offer_lapsed = 0"
            " WHERE id = ?", booking["id"])
    ctx.log("guest_remove", actor["id"], member["id"], trip_id)
    ctx.email(member, "guest_changed", trip)
    if booking["status"] == "going":
        tell_contacts_of_late_dropout(ctx, trip, member)
    waitlist.settle(ctx, trip_id)
    return _status(ctx, trip_id, member["id"])


def can_accept(ctx, trip, booking):
    if trip["cancelled"] or ctx.started(trip) or booking["status"] != "waiting":
        return False
    if waitlist.in_late_window(ctx, trip):
        return booking["id"] in [b["id"] for b in waitlist.late_eligible(ctx, trip)]
    return (booking["offer_expires_at"] is not None
            and trip["places"] > waitlist.taken(ctx, trip["id"]))


def accept(ctx, trip_id, actor, member):
    trip = open_trip(ctx, trip_id)
    booking = _existing(ctx, trip, member)
    if booking["status"] == "going":
        return {"status": "going"}   # a second click
    if not can_accept(ctx, trip, booking):
        raise Refused(409, "Sorry, there is no place for you to accept at the moment.")
    free = trip["places"] - waitlist.taken(ctx, trip_id)
    keep_guest = waitlist.size(booking) <= free
    waitlist.give_place(ctx, booking, keep_guest)
    ctx.log("accept", actor["id"], member["id"], trip_id)
    ctx.email(member, "promoted", trip,
              guest_name=booking["guest_name"] if keep_guest else None)
    waitlist.settle(ctx, trip_id)
    return {"status": "going"}
