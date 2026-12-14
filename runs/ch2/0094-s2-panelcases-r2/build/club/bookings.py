"""Signing up, dropping out and accepting a place, for yourself or (organisers) for others."""
from . import mail, places
from .clock import iso, local_text
from .errors import Refused

NO_ROOM_FOR_GUEST = "There isn't room for your guest; your own place is unchanged."
BY_ORGANISER = "An organiser did this for you."


def state(op, trip, member_id):
    """Where a member stands on a trip, as returned to callers."""
    booking = places.booking_of(op, trip["id"], member_id)
    if booking is None:
        return {"status": "not_signed_up"}
    result = {"status": booking["status"]}
    if booking["status"] == "waiting":
        result["position"] = places.position(op, booking)
    if booking["guest_name"]:
        result["guest_name"] = booking["guest_name"]
    if (booking["offer_until"] is not None and places.is_open(op, trip)
            and not places.is_late(op, trip)):
        deadline = places.offer_deadline(op, trip, booking)
        result["offer_expires_at"] = iso(deadline)
        result["message"] = ("A place is held for you until "
                             f"{local_text(deadline, op.config.zone)}.")
    elif booking["status"] == "waiting" and places.is_open(op, trip):
        free = places.free_places(op, trip)
        if free > 0 and places.is_late(op, trip):
            result["message"] = ("A place is free. The first to accept it gets it."
                                 if free >= places.party(booking) else
                                 "One place is free, but you need two for you and your guest.")
        elif free > 0 and op.one("SELECT 1 FROM bookings WHERE trip_id=?"
                                 " AND offer_until IS NOT NULL", trip["id"]):
            result["message"] = "The free place is being held for someone ahead of you."
    return result


def _open_trip(op, trip_id):
    trip = op.one("SELECT * FROM trips WHERE id=?", trip_id)
    if trip is None:
        raise Refused(404, "There is no such trip.")
    if trip["cancelled"]:
        raise Refused(409, "This trip has been cancelled.")
    if places.started(op, trip):
        raise Refused(409, "This trip has already started.")
    return trip


def _confirm(op, kind, actor, member_id, trip, note=""):
    """Send a member the confirmation of something done to their booking."""
    current = state(op, trip, member_id)
    lines = [note]
    if kind in ("guest_added", "guest_changed", "guest_removed"):
        if current["status"] == "going":
            lines.append("You are going.")
        else:
            lines.append(f"You are on the waiting list, number {current['position']}.")
    if kind in ("signup_waiting", "guest_added", "guest_removed"):
        lines.append(current.get("message", ""))
    booking = places.booking_of(op, trip["id"], member_id)
    if booking is not None and booking["guest_name"]:
        lines.append(f"Your guest: {booking['guest_name']}.")
    if actor["id"] != member_id:
        lines.append(BY_ORGANISER)
    mail.queue(op, kind, member_id, trip, position=current.get("position", ""),
               note="".join(line + "\n" for line in lines if line))


def sign_up(op, actor, member_id, trip_id, guest_name):
    trip = _open_trip(op, trip_id)
    if guest_name and not op.config.guests_per_member:
        raise Refused(409, "Guests cannot be brought at the moment.")
    booking = places.booking_of(op, trip_id, member_id)
    if booking is None:
        _join(op, actor, member_id, trip, guest_name)
    elif guest_name and guest_name != booking["guest_name"]:
        _set_guest(op, actor, member_id, trip, booking, guest_name)
    # Otherwise they are signing up again, which changes nothing.
    places.send_reminders(op, trip_id)
    return state(op, trip, member_id)


def _join(op, actor, member_id, trip, guest_name):
    trip_id = trip["id"]
    someone_waiting = bool(places.bookings(op, trip_id, "waiting"))
    seq = op.one("SELECT COALESCE(MAX(seq), 0) + 1 AS n FROM bookings WHERE trip_id=?",
                 trip_id)["n"]
    op.run("INSERT INTO bookings (trip_id, member_id, status, guest_name, seq)"
           " VALUES (?,?,'waiting',?,?)", trip_id, member_id, guest_name, seq)
    op.log(actor["id"], "signup", trip_id, member_id,
           f"with guest {guest_name}" if guest_name else "")
    if places.is_late(op, trip):
        # Nothing is handed out now, but nobody is in the way of a free place either.
        if not someone_waiting and places.free_places(op, trip) >= (2 if guest_name else 1):
            places.set_going(op, trip_id, member_id)
    places.settle(op, trip_id, quiet=member_id)
    going = places.booking_of(op, trip_id, member_id)["status"] == "going"
    _confirm(op, "signup_going" if going else "signup_waiting", actor, member_id, trip)


def _room_for_guest(op, trip):
    """Whether someone with a place can add a guest without jumping anyone."""
    free = places.free_places(op, trip)
    if places.is_late(op, trip):
        return free >= 1 and not places.bookings(op, trip["id"], "waiting")
    held = op.one("SELECT 1 FROM bookings WHERE trip_id=? AND offer_until IS NOT NULL",
                  trip["id"])
    return free - (1 if held else 0) >= 1


def _set_guest(op, actor, member_id, trip, booking, guest_name):
    """Add a guest to an existing booking, or change the guest's name."""
    trip_id = trip["id"]
    adding = not booking["guest_name"]
    if adding and booking["status"] == "going":
        if not _room_for_guest(op, trip):
            raise Refused(409, NO_ROOM_FOR_GUEST)
    op.run("UPDATE bookings SET guest_name=? WHERE trip_id=? AND member_id=?",
           guest_name, trip_id, member_id)
    kind = "guest_added" if adding else "guest_changed"
    op.log(actor["id"], kind, trip_id, member_id, guest_name)
    places.settle(op, trip_id, quiet=member_id)
    _confirm(op, kind, actor, member_id, trip)


def drop_out(op, actor, member_id, trip_id, guest_only):
    trip = _open_trip(op, trip_id)
    booking = places.booking_of(op, trip_id, member_id)
    if booking is None or (guest_only and not booking["guest_name"]):
        return state(op, trip, member_id)    # already done: a second click is fine
    if guest_only:
        op.run("UPDATE bookings SET guest_name=NULL WHERE trip_id=? AND member_id=?",
               trip_id, member_id)
        kind, detail = "guest_removed", booking["guest_name"]
    else:
        op.run("DELETE FROM bookings WHERE trip_id=? AND member_id=?", trip_id, member_id)
        kind, detail = "dropout", ""
    op.log(actor["id"], kind, trip_id, member_id, detail)
    places.settle(op, trip_id, quiet=member_id)
    _confirm(op, kind, actor, member_id, trip)
    if booking["status"] == "going" and places.is_late(op, trip):
        note = "Only their guest has dropped out." if guest_only else ""
        places.tell_contacts(op, "late_dropout", trip, actor["id"], member_id, note)
    places.send_reminders(op, trip_id)
    return state(op, trip, member_id)


def accept(op, actor, member_id, trip_id, without_guest):
    """Take a held place, or (late on) a free one."""
    trip = _open_trip(op, trip_id)
    booking = places.booking_of(op, trip_id, member_id)
    if booking is None:
        raise Refused(409, "You are not on the waiting list for this trip.")
    if booking["status"] == "going":
        return state(op, trip, member_id)
    free = places.free_places(op, trip)
    late = places.is_late(op, trip)
    if late:
        if free < 1:
            raise Refused(409, "Sorry, that place has been taken.")
        keep_guest = not without_guest
        if keep_guest and free < places.party(booking):
            raise Refused(409, "You need two free places for you and your guest. You can accept "
                               "when there are two, or come without your guest.")
    else:
        if booking["offer_until"] is None or free < 1:
            raise Refused(409, "Sorry, that place has been taken or is no longer held for you.")
        keep_guest = False    # a held place is a single one
    places.set_going(op, trip_id, member_id, keep_guest)
    note = ""
    if booking["guest_name"] and not keep_guest:
        note = f"Your guest {booking['guest_name']} has been taken off the booking."
    op.log(actor["id"], "accept", trip_id, member_id, note)
    places.settle(op, trip_id, quiet=member_id)
    _confirm(op, "accepted", actor, member_id, trip, note)
    if late:
        places.tell_contacts(op, "late_accept", trip, actor["id"], member_id)
    places.send_reminders(op, trip_id)
    return state(op, trip, member_id)
