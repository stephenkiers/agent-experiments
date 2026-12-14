"""Signing up, dropping out and accepting a free place."""
from . import places
from .operation import BOOKING_MAIL, Refused
from .places import booking_for, free_places, size, waiting, who_is_going

HELD = "That place is being held for someone on the waiting list"
TAKEN = "That place has already been taken"


def open_trip(op, trip_id):
    """The trip, if places on it can still change."""
    trip = places.trip_by_id(op.db, trip_id)
    if trip is None:
        raise Refused("There is no such trip", 404)
    if trip["cancelled"]:
        raise Refused("This trip has been cancelled")
    if op.started(trip):
        raise Refused("This trip has already started")
    return trip


def _note(on_behalf):
    return "An organiser made this change for you.\n\n" if on_behalf else ""


def _status(op, trip_id, member_id):
    booking = booking_for(op.db, trip_id, member_id)
    if booking["going"]:
        return {"status": "going"}
    return {"status": "waiting", "position": places.position(op.db, booking)}


def sign_up(op, actor, member, trip_id, guest):
    """Also adds or renames the guest of an existing booking."""
    trip = open_trip(op, trip_id)
    on_behalf = actor["id"] != member["id"]
    if guest and not op.config["max_guests"]:
        raise Refused("Guests can't be booked")
    booking = booking_for(op.db, trip_id, member["id"])
    if booking is None:
        _new_booking(op, actor, member, trip, guest, on_behalf)
    elif guest and guest != booking["guest_name"]:
        _set_guest(op, actor, member, trip, booking, guest, on_behalf)
    elif (on_behalf and not booking["going"] and op.is_late(trip)
          and free_places(op.db, trip) >= size(booking)):
        _take_place(op, actor, member, trip, booking, on_behalf)
    return _status(op, trip_id, member["id"])


def _new_booking(op, actor, member, trip, guest, on_behalf):
    queue = waiting(op.db, trip["id"])
    op.withdraw(member["id"], trip["id"], ["dropout"])
    booking_id = op.db.run("INSERT INTO bookings (trip_id, member_id, guest_name) "
                           "VALUES (?, ?, ?)", trip["id"], member["id"], guest)
    booking = places.booking_by_id(op.db, booking_id)
    # Late on, nothing moves by itself. A newcomer takes a free place only if nobody is waiting
    # for it, or an organiser is signing them up.
    if op.is_late(trip) and (on_behalf or not queue) and free_places(op.db, trip) >= size(booking):
        places.promote(op, booking)

    def confirm():
        current = places.booking_by_id(op.db, booking_id)
        if current["going"]:
            op.send("signup", member, trip, who_is_going=who_is_going(current),
                    organiser_note=_note(on_behalf))
        else:
            op.send("waiting", member, trip, position=places.position(op.db, current),
                    with_guest=f", with your guest {guest}" if guest else "",
                    organiser_note=_note(on_behalf))

    places.update(op, trip["id"], confirm=confirm, confirming=booking_id)
    op.record(actor, "sign_up", trip["id"], member["id"],
              _status(op, trip["id"], member["id"])["status"]
              + (f", guest {guest}" if guest else ""))


def _set_guest(op, actor, member, trip, booking, guest, on_behalf):
    old = booking["guest_name"]
    if not old and booking["going"]:
        free = free_places(op.db, trip)
        kept_for_others = trip["offer_booking_id"] is not None or (
            waiting(op.db, trip["id"]) and (op.is_late(trip) and not on_behalf))
        if free < 1:
            raise Refused("The trip is full")
        if kept_for_others:
            raise Refused(HELD)
    op.db.run("UPDATE bookings SET guest_name = ?, told = 0 WHERE id = ?", guest, booking["id"])
    change = f"Your guest is now {guest}." if old else f"Your guest {guest} has been added."
    op.send("guest", member, trip, guest_change=change, organiser_note=_note(on_behalf))
    op.record(actor, "guest_changed" if old else "guest_added", trip["id"], member["id"], guest)
    places.update(op, trip["id"])


def drop_out(op, actor, member, trip_id, guest_only):
    trip = open_trip(op, trip_id)
    on_behalf = actor["id"] != member["id"]
    booking = booking_for(op.db, trip_id, member["id"])
    if booking is None:
        raise Refused("There is no booking on this trip to drop out of")
    late_notice = booking["going"] and op.is_late(trip)
    if guest_only:
        guest = booking["guest_name"]
        if not guest:
            raise Refused("There is no guest on this booking")
        op.db.run("UPDATE bookings SET guest_name = NULL, told = 0 WHERE id = ?", booking["id"])
        op.send("guest", member, trip, organiser_note=_note(on_behalf),
                guest_change=f"Your guest {guest} has been taken off the trip.")
        op.record(actor, "guest_removed", trip_id, member["id"], guest)
        if late_notice:
            op.notify_contacts(trip_id, f"{member['name']}'s guest is no longer coming.")
    else:
        remove_booking(op, trip, booking)
        op.send("dropout", member, trip, organiser_note=_note(on_behalf))
        op.record(actor, "drop_out", trip_id, member["id"],
                  "had a place" if booking["going"] else "was waiting")
        if late_notice:
            op.notify_contacts(trip_id, f"{member['name']} has dropped out "
                                        f"({size(booking)} place(s) given up).")
    places.update(op, trip_id)


def remove_booking(op, trip, booking):
    if trip["offer_booking_id"] == booking["id"]:
        places.end_offer(op, trip)
    op.withdraw(booking["member_id"], trip["id"], BOOKING_MAIL)
    op.db.run("DELETE FROM bookings WHERE id = ?", booking["id"])


def accept(op, actor, member, trip_id):
    trip = open_trip(op, trip_id)
    booking = booking_for(op.db, trip_id, member["id"])
    if booking is None:
        raise Refused("You can only accept a place if you are on the waiting list")
    if not booking["going"]:
        free = free_places(op.db, trip)
        offered = trip["offer_booking_id"] == booking["id"]
        if free <= 0:
            raise Refused(TAKEN)
        if not op.is_late(trip) and not offered:
            if trip["offer_booking_id"] is not None:
                raise Refused(HELD)
            if booking["passed"]:
                raise Refused("Your offer of that place has run out")
            raise Refused("There is no free place for you to accept")
        _take_place(op, actor, member, trip, booking, actor["id"] != member["id"])
    return _status(op, trip_id, member["id"])


def _take_place(op, actor, member, trip, booking, on_behalf):
    """A waiting member takes a free place, leaving their guest if there is only room for one."""
    guest = booking["guest_name"]
    alone = bool(guest) and free_places(op.db, trip) < 2
    booking = places.promote(op, booking, drop_guest=alone)
    op.send("promoted_without_guest" if alone else "promoted", member, trip,
            who_is_going=who_is_going(booking), guest=guest, organiser_note=_note(on_behalf))
    op.record(actor, "accept", trip["id"], member["id"],
              f"without guest {guest}" if alone else "")
    places.update(op, trip["id"])
