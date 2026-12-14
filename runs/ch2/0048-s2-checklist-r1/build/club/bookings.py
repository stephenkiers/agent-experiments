"""Who has a place and who is waiting: sign-up, drop-out, accept and reminders.

A booking takes one place, or two with a guest. A guest never travels separately.
Outside the late window, free places go to the waiting list automatically. Inside it,
those waiting are asked and the first to accept gets the place.
"""
from . import clock, fields, mail
from .errors import Refused


def size(booking) -> int:
    return 2 if booking["guest_name"] else 1


def places_taken(ctx, trip_id) -> int:
    return ctx.db.execute(
        "SELECT COALESCE(SUM(1 + (guest_name IS NOT NULL)), 0) FROM bookings "
        "WHERE trip_id = ? AND status = 'going'", (trip_id,)).fetchone()[0]


def free_places(ctx, trip) -> int:
    """Negative when an organiser has cut the places below the number going."""
    return trip["places"] - places_taken(ctx, trip["id"])


def find(ctx, trip_id, member_id):
    return ctx.db.execute("SELECT * FROM bookings WHERE trip_id = ? AND member_id = ?",
                          (trip_id, member_id)).fetchone()


def waiting(ctx, trip_id):
    return ctx.db.execute(
        "SELECT * FROM bookings WHERE trip_id = ? AND status = 'waiting' ORDER BY id",
        (trip_id,)).fetchall()


def position(ctx, booking) -> int:
    return ctx.db.execute(
        "SELECT COUNT(*) FROM bookings WHERE trip_id = ? AND status = 'waiting' AND id <= ?",
        (booking["trip_id"], booking["id"])).fetchone()[0]


def in_late_window(ctx, trip) -> bool:
    return ctx.now >= trip["starts_at"] - ctx.config.late_window_hours * 3600


def check_open(ctx, trip):
    if trip["cancelled"]:
        raise Refused(409, "This trip has been cancelled.")
    if ctx.now >= trip["starts_at"]:
        raise Refused(409, "This trip has already started.")


def _member(ctx, member_id):
    return ctx.db.execute("SELECT * FROM members WHERE id = ?", (member_id,)).fetchone()


def _held_for_waiting(ctx, trip, free) -> bool:
    """In the late window a free place belongs to those already waiting who fit it."""
    return in_late_window(ctx, trip) and any(size(b) <= free for b in waiting(ctx, trip["id"]))


def settle(ctx, trip):
    """Pass free places to the waiting list. Call after anything that may free one."""
    if trip["cancelled"] or ctx.now >= trip["starts_at"]:
        return
    late = in_late_window(ctx, trip)
    for booking in waiting(ctx, trip["id"]):
        fits = size(booking) <= free_places(ctx, trip)
        if late:
            # Forget offers that can no longer be taken up, so the next free place
            # is announced again.
            if fits and not booking["offered"]:
                mail.place_offered(ctx, _member(ctx, booking["member_id"]), trip)
            ctx.db.execute("UPDATE bookings SET offered = ? WHERE id = ?",
                           (fits, booking["id"]))
        elif fits:
            # A pair that doesn't fit is passed over but keeps its turn.
            _give_place(ctx, booking)
            mail.moved_up(ctx, _member(ctx, booking["member_id"]), trip, booking["guest_name"])


def _give_place(ctx, booking):
    ctx.db.execute("UPDATE bookings SET status = 'going', offered = 0 WHERE id = ?",
                   (booking["id"],))


def send_reminders(ctx, trip):
    """Remind anyone with a place who is due one. Safe to call at any time."""
    if trip["cancelled"] or not (
            clock.reminder_time(trip["starts_at"], ctx.config) <= ctx.now < trip["starts_at"]):
        return
    due = ctx.db.execute(
        "SELECT m.*, b.guest_name FROM bookings b JOIN members m ON m.id = b.member_id "
        "LEFT JOIN reminders r ON r.trip_id = b.trip_id AND r.member_id = b.member_id "
        "WHERE b.trip_id = ? AND b.status = 'going' AND m.active "
        "AND r.starts_at IS NOT ? ORDER BY b.id", (trip["id"], trip["starts_at"])).fetchall()
    for member in due:
        mail.reminder(ctx, member, trip, member["guest_name"])
        ctx.db.execute("INSERT OR REPLACE INTO reminders VALUES (?, ?, ?)",
                       (trip["id"], member["id"], trip["starts_at"]))


def status_of(ctx, booking) -> dict:
    if booking["status"] == "going":
        return {"status": "going"}
    return {"status": "waiting", "position": position(ctx, booking)}


def sign_up(ctx, trip, member, guest_name, by_organiser) -> dict:
    """Book a place (or join the waiting list), or add a guest to an existing booking."""
    check_open(ctx, trip)
    if guest_name is not None:
        guest_name = fields.text(guest_name, "guest_name", limit=100)
        if trip["places"] < 2:
            raise Refused(409, "This trip has only one place, so there is no room for a guest.")

    booking = find(ctx, trip["id"], member["id"])
    if booking:
        if guest_name is not None:
            _add_guest(ctx, trip, member, booking, guest_name, by_organiser)
        # Asking twice changes nothing and sends nothing.
    else:
        needed = 2 if guest_name else 1
        free = free_places(ctx, trip)
        going = needed <= free and not _held_for_waiting(ctx, trip, free)
        ctx.db.execute(
            "INSERT INTO bookings (trip_id, member_id, status, guest_name) VALUES (?, ?, ?, ?)",
            (trip["id"], member["id"], "going" if going else "waiting", guest_name))
        if going:
            mail.signed_up(ctx, member, trip, guest_name, by_organiser)
        else:
            mail.joined_waiting_list(
                ctx, member, trip, position(ctx, find(ctx, trip["id"], member["id"])),
                guest_name, by_organiser)
    send_reminders(ctx, trip)
    return status_of(ctx, find(ctx, trip["id"], member["id"]))


def _add_guest(ctx, trip, member, booking, guest_name, by_organiser):
    if booking["guest_name"]:
        if booking["guest_name"] == guest_name:
            return
        raise Refused(409, "Only one guest is allowed on each trip.")
    free = free_places(ctx, trip)
    needed = 1 if booking["status"] == "going" else 2
    if free < needed or (booking["status"] == "going" and _held_for_waiting(ctx, trip, free)):
        raise Refused(409, "There is no free place for a guest. Your booking has not changed.")
    ctx.db.execute("UPDATE bookings SET guest_name = ? WHERE id = ?", (guest_name, booking["id"]))
    mail.guest_added(ctx, member, trip, guest_name, by_organiser)
    settle(ctx, trip)


def remove_guest(ctx, trip, member, by_organiser):
    check_open(ctx, trip)
    booking = find(ctx, trip["id"], member["id"])
    if not booking or not booking["guest_name"]:
        raise Refused(409, "There is no guest on this booking.")
    ctx.db.execute("UPDATE bookings SET guest_name = NULL WHERE id = ?", (booking["id"],))
    mail.guest_removed(ctx, member, trip, booking["guest_name"], by_organiser)
    settle(ctx, trip)
    send_reminders(ctx, trip)


def drop_out(ctx, trip, member, by_organiser):
    """Allowed until the trip starts: a late 'I can't come' beats a no-show."""
    check_open(ctx, trip)
    booking = find(ctx, trip["id"], member["id"])
    if not booking:
        raise Refused(409, "Not signed up for this trip.")
    ctx.db.execute("DELETE FROM bookings WHERE id = ?", (booking["id"],))
    mail.dropped_out(ctx, member, trip, by_organiser)
    if not by_organiser and booking["status"] == "going" and in_late_window(ctx, trip):
        for contact in mail.contacts(ctx, trip["id"]):
            if contact["id"] != member["id"]:
                mail.late_dropout(ctx, contact, trip, member, booking["guest_name"])
    settle(ctx, trip)
    send_reminders(ctx, trip)


def accept(ctx, trip, member) -> dict:
    check_open(ctx, trip)
    booking = find(ctx, trip["id"], member["id"])
    if not booking:
        raise Refused(409, "Not on the waiting list for this trip.")
    if booking["status"] == "going":
        return {"status": "going"}
    if not booking["offered"] or size(booking) > free_places(ctx, trip):
        raise Refused(409, "There is no place to accept at the moment. "
                           "Your turn on the waiting list has not changed.")
    _give_place(ctx, booking)
    mail.moved_up(ctx, member, trip, booking["guest_name"])
    settle(ctx, trip)
    send_reminders(ctx, trip)
    return {"status": "going"}
