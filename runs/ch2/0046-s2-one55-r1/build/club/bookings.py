"""Places and the waiting list.

A booking is one member, optionally with one guest, and is either going or
waiting. Outside the late window a free place goes at once to the first waiting
booking that fits. Inside it, everyone waiting is emailed and the first to
accept gets the place.
"""

from datetime import timedelta

from . import notices
from .context import Refused
from .settings import parse_time


def size(booking):
    return 2 if booking["guest_name"] else 1


def places_taken(ctx, trip_id):
    return ctx.one("SELECT COALESCE(SUM(1 + (guest_name IS NOT NULL)), 0) FROM bookings"
                   " WHERE trip_id = ? AND status = 'going'", trip_id)[0]


def free_places(ctx, trip):
    # Negative when an organiser has reduced places below the number going.
    return trip["places"] - places_taken(ctx, trip["id"])


def has_started(ctx, trip):
    return ctx.now >= parse_time(trip["starts_at"])


def in_late_window(ctx, trip):
    window = timedelta(hours=ctx.settings.late_window_hours)
    return parse_time(trip["starts_at"]) - ctx.now <= window


def waiting_list(ctx, trip_id):
    return ctx.all("SELECT * FROM bookings WHERE trip_id = ? AND status = 'waiting'"
                   " ORDER BY id", trip_id)


def find(ctx, trip_id, member_id):
    return ctx.one("SELECT * FROM bookings WHERE trip_id = ? AND member_id = ?",
                   trip_id, member_id)


def position(ctx, booking):
    return ctx.one("SELECT COUNT(*) FROM bookings WHERE trip_id = ? AND status = 'waiting'"
                   " AND id <= ?", booking["trip_id"], booking["id"])[0]


def state(ctx, trip, member_id):
    """A member's own view: none, going, waiting (with position) or offered."""
    booking = find(ctx, trip["id"], member_id)
    if not booking:
        return {"status": "none"}
    result = {"status": booking["status"]}
    if booking["status"] == "waiting":
        if (booking["offered"] and not trip["cancelled"] and not has_started(ctx, trip)
                and in_late_window(ctx, trip) and size(booking) <= free_places(ctx, trip)):
            result["status"] = "offered"
        else:
            result["position"] = position(ctx, booking)
    if booking["guest_name"]:
        result["guest_name"] = booking["guest_name"]
    return result


def _member(ctx, member_id):
    return ctx.one("SELECT * FROM members WHERE id = ?", member_id)


def _give_place(ctx, trip, booking):
    ctx.run("UPDATE bookings SET status = 'going', offered = 0 WHERE id = ?", booking["id"])
    notices.has_place(ctx, _member(ctx, booking["member_id"]), trip, booking["guest_name"])


def settle(ctx, trip, place_freed=False):
    """Pass free places on. Call after anything that may affect the waiting list."""
    if trip["cancelled"] or has_started(ctx, trip):
        return
    free = free_places(ctx, trip)
    queue = waiting_list(ctx, trip["id"])

    if not in_late_window(ctx, trip):
        ctx.run("UPDATE bookings SET offered = 0 WHERE trip_id = ?", trip["id"])
        for booking in queue:
            # A pair that does not fit is passed over but stays first in line.
            if size(booking) <= free:
                _give_place(ctx, trip, booking)
                free -= size(booking)
        return

    if free <= 0:
        return
    if place_freed:
        tell = queue
    elif any(b["offered"] and size(b) <= free for b in queue):
        return
    else:
        # Nobody holding an offer can use the place any more: offer it to those
        # who joined since, if one of them can.
        tell = [b for b in queue if not b["offered"]]
        if not any(size(b) <= free for b in tell):
            return
    for booking in tell:
        notices.place_offered(ctx, _member(ctx, booking["member_id"]), trip,
                              free, size(booking))
        ctx.run("UPDATE bookings SET offered = 1 WHERE id = ?", booking["id"])


def _check_open(ctx, trip):
    if trip["cancelled"]:
        raise Refused(409, "This trip has been cancelled.")
    if has_started(ctx, trip):
        raise Refused(409, "This trip has already started.")


def _can_take(ctx, trip, needed):
    """Whether places can be taken directly, without jumping the waiting list."""
    free = free_places(ctx, trip)
    return needed <= free and not any(size(b) <= free for b in waiting_list(ctx, trip["id"]))


def sign_up(ctx, trip, member, guest_name=None):
    _check_open(ctx, trip)
    booking = find(ctx, trip["id"], member["id"])
    if booking:
        if guest_name and guest_name != booking["guest_name"]:
            _set_guest(ctx, trip, member, booking, guest_name)
    else:
        status = "going" if _can_take(ctx, trip, 2 if guest_name else 1) else "waiting"
        ctx.run("INSERT INTO bookings (trip_id, member_id, guest_name, status)"
                " VALUES (?, ?, ?, ?)", trip["id"], member["id"], guest_name, status)
        booking = find(ctx, trip["id"], member["id"])
        if status == "going":
            notices.has_place(ctx, member, trip, guest_name)
        else:
            notices.waiting(ctx, member, trip, guest_name, position(ctx, booking))
        settle(ctx, trip)

    booking = find(ctx, trip["id"], member["id"])
    if booking["status"] == "going":
        return {"status": "going"}
    return {"status": "waiting", "position": position(ctx, booking)}


def _set_guest(ctx, trip, member, booking, guest_name):
    adding = not booking["guest_name"]
    if adding and booking["status"] == "going" and not _can_take(ctx, trip, 1):
        raise Refused(409, "There is no free place for a guest. Your own place is unchanged.")
    ctx.run("UPDATE bookings SET guest_name = ? WHERE id = ?", guest_name, booking["id"])
    notices.guest_changed(ctx, member, trip, guest_name)
    settle(ctx, trip)


def accept(ctx, trip, member):
    _check_open(ctx, trip)
    booking = find(ctx, trip["id"], member["id"])
    if booking and booking["status"] == "going":
        return {"status": "going"}
    if not booking or not booking["offered"] or not in_late_window(ctx, trip):
        raise Refused(409, "There is no place on offer to you.")
    if size(booking) > free_places(ctx, trip):
        raise Refused(409, "Sorry, there are not enough free places now. "
                           "You are still on the waiting list.")
    _give_place(ctx, trip, booking)
    return {"status": "going"}


def _report_late_dropout(ctx, trip, member, what):
    if in_late_window(ctx, trip):
        for contact in ctx.all(
                "SELECT m.* FROM trip_contacts c JOIN members m ON m.id = c.member_id"
                " WHERE c.trip_id = ? AND m.active AND m.id != ?", trip["id"], member["id"]):
            notices.late_dropout(ctx, contact, trip, member["name"], what)


def drop_out(ctx, trip, member, guest_only=False):
    _check_open(ctx, trip)
    booking = find(ctx, trip["id"], member["id"])
    if not booking:
        raise Refused(409, "Not signed up for this trip.")
    was_going = booking["status"] == "going"
    if guest_only:
        if not booking["guest_name"]:
            raise Refused(409, "There is no guest on this booking.")
        ctx.run("UPDATE bookings SET guest_name = NULL WHERE id = ?", booking["id"])
        notices.guest_changed(ctx, member, trip, None)
        if was_going:
            _report_late_dropout(ctx, trip, member, "has taken their guest off")
        # Even if waiting: a pair that becomes one person may now fit a free place.
        settle(ctx, trip, place_freed=was_going)
    else:
        ctx.run("DELETE FROM bookings WHERE id = ?", booking["id"])
        notices.dropped_out(ctx, member, trip)
        if was_going:
            _report_late_dropout(ctx, trip, member, "has dropped out")
        settle(ctx, trip, place_freed=was_going)


def release_all(ctx, member_id):
    """Free a removed member's bookings on upcoming trips, without emailing them."""
    rows = ctx.all("SELECT b.id AS booking_id, b.status, t.* FROM bookings b"
                   " JOIN trips t ON t.id = b.trip_id WHERE b.member_id = ?", member_id)
    for trip in rows:
        if not trip["cancelled"] and not has_started(ctx, trip):
            ctx.run("DELETE FROM bookings WHERE id = ?", trip["booking_id"])
            settle(ctx, trip, place_freed=trip["status"] == "going")
