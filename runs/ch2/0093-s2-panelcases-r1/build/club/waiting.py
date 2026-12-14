"""The rules for places and the waiting list, and what happens as time passes.

Request handlers only record what somebody did. :func:`run_due` then does what
follows from it: moving people up, offering places and sending reminders. It is
called before and after every request and by the background timer.

Outside the late window (the last ``late_window_hours`` before the start):
  * a free place goes to the first person waiting who fits;
  * if only members with guests are waiting and one place is free, the first is
    offered it alone and it is held for them for ``claim_hours``.
Inside the late window nothing is handed out: everyone waiting is emailed and
the first to accept gets the place.
"""
from datetime import timedelta

from . import mail, timeutil


def size(booking):
    """How many places a booking needs: the member, plus any guest."""
    return 1 if booking["guest_name"] is None else 2


def bookings(ctx, trip_id, status):
    return ctx.all("SELECT * FROM bookings WHERE trip_id = ? AND status = ? ORDER BY id",
                   trip_id, status)


def places_taken(ctx, trip_id):
    return sum(size(b) for b in bookings(ctx, trip_id, "going"))


def free_places(ctx, trip):
    """Can be negative: cutting places never takes anyone off a trip."""
    return trip["places"] - places_taken(ctx, trip["id"])


def has_room_for(ctx, trip, places):
    """Whether somebody not already owed a place may take this many now."""
    if free_places(ctx, trip) < places:
        return False
    waiting = bookings(ctx, trip["id"], "waiting")
    if ctx.in_late_window(trip):
        return not waiting  # freed places belong to the waiting list
    return not any(b["hold_until"] for b in waiting)


def upcoming_trips(ctx):
    return ctx.all("SELECT * FROM trips WHERE NOT cancelled AND starts_at > ?"
                   " ORDER BY starts_at, id", timeutil.stamp(ctx.now))


def run_due(ctx):
    for trip in upcoming_trips(ctx):
        settle(ctx, trip)
        send_reminders(ctx, trip)


def settle(ctx, trip):
    """Bring one trip's waiting list up to date. Returns the member ids moved up."""
    if ctx.in_late_window(trip):
        _offer_late(ctx, trip)
        return []
    ctx.run("UPDATE trips SET offered_free = 0 WHERE id = ? AND offered_free != 0", trip["id"])
    ctx.run("UPDATE bookings SET offered = 0 WHERE trip_id = ? AND offered", trip["id"])

    moved = []
    while True:
        free = free_places(ctx, trip)
        if free <= 0:
            # The next place to come free is a new one for everybody.
            _clear_holds(ctx, trip)
            return moved
        waiting = bookings(ctx, trip["id"], "waiting")
        holder = next((b for b in waiting if b["hold_until"]), None)
        if holder:
            if free >= 2:  # room for pairs again, so the normal order applies
                ctx.run("UPDATE bookings SET hold_until = NULL WHERE id = ?", holder["id"])
            elif size(holder) == 1:  # took their guest off
                moved.append(_move_up(ctx, trip, holder))
            elif ctx.now >= timeutil.parse(holder["hold_until"]):
                ctx.run("UPDATE bookings SET hold_until = NULL, lapsed = 1 WHERE id = ?",
                        holder["id"])
                ctx.log(None, "offer_lapsed", trip["id"], holder["member_id"])
            else:
                return moved
            continue
        fits = next((b for b in waiting if size(b) <= free), None)
        if fits:
            moved.append(_move_up(ctx, trip, fits))
            continue
        pair = next((b for b in waiting if not b["lapsed"]), None)
        if pair:
            _hold(ctx, trip, pair)
        return moved


def _clear_holds(ctx, trip):
    ctx.run("UPDATE bookings SET hold_until = NULL, lapsed = 0 WHERE trip_id = ?"
            " AND (hold_until IS NOT NULL OR lapsed)", trip["id"])


def _member(ctx, member_id):
    return ctx.one("SELECT * FROM members WHERE id = ?", member_id)


def _move_up(ctx, trip, booking):
    ctx.run("UPDATE bookings SET status = 'going', hold_until = NULL, offered = 0"
            " WHERE id = ?", booking["id"])
    member = _member(ctx, booking["member_id"])
    mail.queue(ctx, "promoted", member=member, trip=trip,
               guest_line=guest_line(booking["guest_name"]))
    ctx.log(None, "moved_up", trip["id"], member["id"])
    return member["id"]


def _hold(ctx, trip, booking):
    until = min(ctx.now + timedelta(hours=ctx.config.claim_hours), ctx.window_start(trip))
    ctx.run("UPDATE bookings SET hold_until = ? WHERE id = ?",
            timeutil.stamp(until), booking["id"])
    mail.queue(ctx, "offer_held", member=_member(ctx, booking["member_id"]), trip=trip,
               booking_id=booking["id"], guest=booking["guest_name"],
               deadline=ctx.when(timeutil.stamp(until)))
    ctx.log(None, "place_held", trip["id"], booking["member_id"])


def _offer_late(ctx, trip):
    _clear_holds(ctx, trip)
    free = max(free_places(ctx, trip), 0)
    announced = ctx.one("SELECT offered_free FROM trips WHERE id = ?", trip["id"])[0]
    if free > announced:  # another place came free: tell everyone again
        ctx.run("UPDATE bookings SET offered = 0 WHERE trip_id = ?", trip["id"])
    if free != announced:
        ctx.run("UPDATE trips SET offered_free = ? WHERE id = ?", free, trip["id"])
    if not free:
        return
    for booking in bookings(ctx, trip["id"], "waiting"):
        if booking["offered"]:
            continue
        note = ""
        if size(booking) > free:
            note = ("\nThere is not room for your guest as well. You must remove your guest"
                    " from your booking before you can accept.\n")
        mail.queue(ctx, "offer_late", member=_member(ctx, booking["member_id"]), trip=trip,
                   booking_id=booking["id"], guest_note=note)
        ctx.run("UPDATE bookings SET offered = 1 WHERE id = ?", booking["id"])


def guest_line(guest_name):
    return f"\nYour guest: {guest_name}\n" if guest_name else ""


def send_reminders(ctx, trip):
    config = ctx.config
    due = timeutil.reminder_time(timeutil.parse(trip["starts_at"]), config.reminder_days,
                                 config.reminder_hour, config.zone)
    if ctx.now < due:
        return
    for booking in bookings(ctx, trip["id"], "going"):
        if booking["reminded_for"] == trip["starts_at"]:
            continue
        mail.queue(ctx, "reminder", member=_member(ctx, booking["member_id"]), trip=trip,
                   booking_id=booking["id"],
                   guest_line=guest_line(booking["guest_name"]))
        ctx.run("UPDATE bookings SET reminded_for = ? WHERE id = ?",
                trip["starts_at"], booking["id"])
