"""What members (or organisers on their behalf) do with a place on a trip."""
from . import notices, places
from .errors import conflict, not_found


def get_trip(ctx, trip_id):
    trip = ctx.one("SELECT * FROM trips WHERE id=?", trip_id)
    if not trip:
        raise not_found("We can't find that trip.")
    return trip


def _open_trip(ctx, trip_id):
    trip = get_trip(ctx, trip_id)
    if places.has_started(ctx, trip):
        raise conflict("This trip has already started.")
    if trip["cancelled"]:
        raise conflict("This trip has been cancelled.")
    return trip


def _find(ctx, trip_id, member_id):
    return ctx.one("SELECT * FROM bookings WHERE trip_id=? AND member_id=?", trip_id, member_id)


def _existing(ctx, trip_id, member_id):
    booking = _find(ctx, trip_id, member_id)
    if not booking:
        raise conflict("There is no booking for this member on this trip.")
    return booking


def position(ctx, booking):
    """1 for the first person waiting."""
    return ctx.one("SELECT COUNT(*) FROM bookings WHERE trip_id=? AND status='waiting'"
                   " AND id<=?", booking["trip_id"], booking["id"])[0]


def _status(ctx, trip_id, member_id):
    booking = _find(ctx, trip_id, member_id)
    if not booking:
        return {"status": "none"}
    if booking["status"] == "going":
        return {"status": "going"}
    return {"status": "waiting", "position": position(ctx, booking)}


def _check_signups_open(ctx, trip):
    if places.signups_closed(ctx, trip):
        raise conflict("Sorry, sign-ups for this trip have closed.")


def _check_room_to_wait(ctx, trip, member_id):
    """Refuse a new booking left waiting on a list that was already full.

    Raising undoes the whole sign-up, as it is all one transaction.
    """
    limit = trip["reserve_limit"]
    if limit is None or _find(ctx, trip["id"], member_id)["status"] == "going":
        return
    if len(places.waiting(ctx, trip["id"])) - 1 >= limit:  # Not counting this one.
        if limit == 0:
            raise conflict("Sorry, there is no free place for this booking, and this trip "
                           "has no waiting list.")
        raise conflict("Sorry, there is no free place for this booking, and the waiting "
                       "list is full.")


def sign_up(ctx, actor_id, member_id, trip_id, guest_name):
    trip = _open_trip(ctx, trip_id)
    booking = _find(ctx, trip_id, member_id)
    if booking:
        # Signing up again changes nothing, except to add a first guest.
        if guest_name is not None and booking["guest_name"] is None:
            _check_signups_open(ctx, trip)
            _add_guest(ctx, actor_id, trip, booking, guest_name)
        return _status(ctx, trip_id, member_id)

    _check_signups_open(ctx, trip)
    others_waiting = places.waiting(ctx, trip_id)
    booking_id = ctx.run(
        "INSERT INTO bookings (trip_id, member_id, status, guest_name) VALUES (?,?,'waiting',?)",
        trip_id, member_id, guest_name).lastrowid
    booking = _find(ctx, trip_id, member_id)
    # At short notice nothing is handed out from the queue, but with nobody
    # ahead there is no queue to jump.
    if (places.is_late(ctx, trip) and not others_waiting
            and places.size(booking) <= places.free(ctx, trip)):
        places.give_place(ctx, booking, guest_name)
    places.allocate(ctx, trip, quiet=booking_id)
    _check_room_to_wait(ctx, trip, member_id)
    ctx.record(actor_id, "signup", member_id, trip_id)

    result = _status(ctx, trip_id, member_id)
    if result["status"] == "going":
        notices.about_trip(ctx, "signed_up", trip, member_id, guest_name)
    else:
        notices.about_trip(ctx, "waitlisted", trip, member_id, guest_name,
                           position=result["position"])
    places.send_reminders(ctx, trip)
    return result


def _add_guest(ctx, actor_id, trip, booking, guest_name):
    no_room = places.free(ctx, trip) < 1
    if booking["status"] == "going" and not no_room:
        # A guest may not take a place that the waiting list has a claim on.
        queue = places.waiting(ctx, trip["id"])
        if places.is_late(ctx, trip):
            no_room = bool(queue)
        else:
            no_room = any(b["offer_kind"] for b in queue)
    if no_room:
        raise conflict("Sorry, there is no free place for a guest on this trip. "
                       "The booking has not changed.")
    if booking["offer_kind"] == "claim":
        places.withdraw_offer(ctx, booking)
    ctx.run("UPDATE bookings SET guest_name=? WHERE id=?", guest_name, booking["id"])
    ctx.record(actor_id, "guest_add", booking["member_id"], trip["id"])
    notices.about_trip(ctx, "guest_changed", trip, booking["member_id"], guest_name)
    places.allocate(ctx, trip)


def remove_guest(ctx, actor_id, member_id, trip_id):
    trip = _open_trip(ctx, trip_id)
    booking = _existing(ctx, trip_id, member_id)
    if booking["guest_name"] is None:
        raise conflict("There is no guest on this booking.")
    if booking["offer_kind"] == "claim":
        places.withdraw_offer(ctx, booking)
    ctx.run("UPDATE bookings SET guest_name=NULL WHERE id=?", booking["id"])
    ctx.record(actor_id, "guest_remove", member_id, trip_id)
    notices.about_trip(ctx, "guest_changed", trip, member_id)
    if booking["status"] == "going" and places.is_late(ctx, trip):
        notices.late_dropout(ctx, trip, member_id, booking["guest_name"])
    places.allocate(ctx, trip)
    places.send_reminders(ctx, trip)
    return _status(ctx, trip_id, member_id)


def drop_out(ctx, actor_id, member_id, trip_id):
    trip = _open_trip(ctx, trip_id)
    booking = _existing(ctx, trip_id, member_id)
    ctx.run("DELETE FROM bookings WHERE id=?", booking["id"])
    notices.discard(ctx, trip_id, member_id)
    ctx.record(actor_id, "dropout", member_id, trip_id)
    notices.about_trip(ctx, "dropped_out", trip, member_id, booking["guest_name"])
    if booking["status"] == "going" and places.is_late(ctx, trip):
        notices.late_dropout(ctx, trip, member_id, booking["guest_name"])
    places.allocate(ctx, trip)
    return {"status": "none"}


def accept(ctx, actor_id, member_id, trip_id):
    trip = _open_trip(ctx, trip_id)
    booking = _existing(ctx, trip_id, member_id)
    if booking["status"] == "going":
        return {"status": "going"}  # Accepting twice is harmless.
    spare = places.free(ctx, trip)
    if not booking["offer_kind"] or spare < 1:
        raise conflict("Sorry, there is no place on offer to you at the moment. "
                       "It may have been taken or the offer may have run out.")
    # With room for one only, the member comes without their guest.
    guest = booking["guest_name"] if places.size(booking) <= spare else None
    places.give_place(ctx, booking, guest)
    ctx.record(actor_id, "accept", member_id, trip_id)
    notices.about_trip(ctx, "signed_up", trip, member_id, guest)
    places.allocate(ctx, trip)
    places.send_reminders(ctx, trip)
    return {"status": "going"}
