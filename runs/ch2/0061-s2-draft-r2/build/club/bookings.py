"""Who gets a place: the rules for signing up, dropping out and the waiting list.

A booking is a member and perhaps one guest; they get places together or wait
together. Outside the last `late_window_hours`, free places pass down the
waiting list automatically. Inside it, everyone waiting is emailed and the first
to accept gets the place.

`settle()` applies those rules, and sends whatever has become due, to one trip.
It is run after every change and by the timer, and is safe to run repeatedly.
"""
from datetime import datetime, time, timedelta

from . import clock, fields, mail, members, trips
from .errors import Refused


def size(booking):
    return 2 if booking["guest_name"] else 1


def in_late_window(ctx, trip):
    return ctx.now >= trip.starts_at - timedelta(hours=ctx.config.late_window_hours)


def can_accept(ctx, trip, booking):
    return (not trip.cancelled and not trip.started(ctx) and in_late_window(ctx, trip)
            and booking["status"] == "waiting" and size(booking) <= trip.free)


def _someone_waiting_fits(trip):
    return any(size(b) <= trip.free for b in trip.waiting)


def _reply(trip, member_id):
    booking = trip.booking(member_id)
    if booking is None:
        return {"status": "none"}
    if booking["status"] == "going":
        return {"status": "going"}
    return {"status": "waiting", "position": trip.position(booking)}


def _set_going(ctx, booking):
    ctx.run("UPDATE bookings SET status = 'going', offered = 0 WHERE id = ?", booking["id"])


def sign_up(ctx, trip_id, member, guest, by_organiser):
    """Book a member, or change their guest.

    `guest` is None to leave the guest alone, "" to remove it, or a name.
    """
    trip = trips.Trip(ctx, trip_id)
    trip.check_open(ctx)
    if guest is not None:
        if not isinstance(guest, str):
            raise Refused(400, "guest_name must be text.")
        guest = fields.text(guest, "guest name") if fields.clean(guest) else ""

    booking = trip.booking(member["id"])
    if booking is None:
        _new_booking(ctx, trip, member, guest or None, by_organiser)
    elif guest is not None and guest != (booking["guest_name"] or ""):
        _change_guest(ctx, trip, member, booking, guest or None, by_organiser)
    settle(ctx, trip_id)
    return _reply(trips.Trip(ctx, trip_id), member["id"])


def _new_booking(ctx, trip, member, guest, by_organiser):
    party = 2 if guest else 1
    # In the late window a newcomer must not jump people who could use a place.
    queue_first = in_late_window(ctx, trip) and _someone_waiting_fits(trip)
    status = "going" if party <= trip.free and not queue_first else "waiting"
    ctx.run("INSERT INTO bookings (trip_id, member_id, status, guest_name) VALUES (?, ?, ?, ?)",
            trip.id, member["id"], status, guest)
    if status == "going":
        mail.got_place(ctx, member, trip, guest, by_organiser)
    else:
        mail.on_waiting_list(ctx, member, trip, guest, len(trip.waiting) + 1, by_organiser)


def _change_guest(ctx, trip, member, booking, guest, by_organiser):
    adding = guest and not booking["guest_name"]
    if adding and booking["status"] == "going":
        if not trip.free:
            raise Refused(409, "There isn't room for a guest. Your own place hasn't changed.")
        if in_late_window(ctx, trip) and _someone_waiting_fits(trip):
            raise Refused(409, "The free place is on offer to the waiting list, so you can't "
                               "add a guest. Your own place hasn't changed.")
    ctx.run("UPDATE bookings SET guest_name = ? WHERE id = ?", guest, booking["id"])
    mail.guest_changed(ctx, member, trip, guest, by_organiser)
    if booking["guest_name"] and not guest and booking["status"] == "going":
        _tell_contacts_if_late(
            ctx, trip.id, f"{member['name']} is no longer bringing {booking['guest_name']}.")


def drop_out(ctx, trip_id, member, by_organiser):
    trip = trips.Trip(ctx, trip_id)
    trip.check_open(ctx)
    booking = trip.booking(member["id"])
    if booking:  # not being on the trip is fine: people click twice
        mail.dropped_out(ctx, member, trip, booking["guest_name"], by_organiser)
        _remove_booking(ctx, member, booking)
        settle(ctx, trip_id)
    return {"status": "none"}


def _remove_booking(ctx, member, booking):
    ctx.run("DELETE FROM bookings WHERE id = ?", booking["id"])
    if booking["status"] == "going":
        guest = f" and their guest {booking['guest_name']}" if booking["guest_name"] else ""
        _tell_contacts_if_late(
            ctx, booking["trip_id"], f"{member['name']}{guest} dropped out.")


def release_all(ctx, member):
    """Take a removed member off every trip that hasn't started."""
    rows = ctx.all(
        "SELECT b.* FROM bookings b JOIN trips t ON t.id = b.trip_id "
        "WHERE b.member_id = ? AND t.starts_at > ? AND t.cancelled = 0",
        member["id"], clock.show(ctx.now))
    for booking in rows:
        _remove_booking(ctx, member, booking)
        settle(ctx, booking["trip_id"])


def accept(ctx, trip_id, member, by_organiser):
    trip = trips.Trip(ctx, trip_id)
    trip.check_open(ctx)
    booking = trip.booking(member["id"])
    if booking is None:
        raise Refused(409, "You're not on the waiting list for this trip.")
    if booking["status"] == "waiting":
        if not can_accept(ctx, trip, booking):
            raise Refused(409, "Sorry, there isn't a free place for you. "
                               "You're still on the waiting list.")
        _set_going(ctx, booking)
        mail.got_place(ctx, member, trip, booking["guest_name"], by_organiser)
        settle(ctx, trip_id)
    return {"status": "going"}


def contact_addresses(ctx, trip_id):
    rows = ctx.all(
        "SELECT m.email FROM contacts c JOIN members m ON m.id = c.member_id "
        "WHERE c.trip_id = ? AND m.active = 1 AND m.organiser = 1 ORDER BY m.id", trip_id)
    if rows:
        return [row["email"] for row in rows]
    return [ctx.config.club_contact
            or ctx.one("SELECT value FROM settings WHERE name = 'first_organiser'")["value"]]


def _tell_contacts_if_late(ctx, trip_id, description):
    trip = trips.Trip(ctx, trip_id)
    if in_late_window(ctx, trip):
        for address in contact_addresses(ctx, trip_id):
            mail.late_dropout(ctx, address, trip, description)


def reminder_time(ctx, trip):
    """`reminder_hour` club time, `reminder_days` before the day of the trip."""
    zone = ctx.config.timezone
    day = trip.starts_at.astimezone(zone).date() - timedelta(days=ctx.config.reminder_days)
    return datetime.combine(day, time(ctx.config.reminder_hour), tzinfo=zone)


def settle(ctx, trip_id):
    trip = trips.Trip(ctx, trip_id)
    if trip.cancelled or trip.started(ctx):
        return
    if in_late_window(ctx, trip):
        _send_offers(ctx, trip)
    else:
        _move_up(ctx, trip)
        trip = trips.Trip(ctx, trip_id)
    _send_reminders(ctx, trip)
    _send_empty_place_alert(ctx, trip)


def settle_all(ctx):
    for row in ctx.all("SELECT id FROM trips WHERE cancelled = 0 AND starts_at > ?",
                       clock.show(ctx.now)):
        settle(ctx, row["id"])


def _move_up(ctx, trip):
    """Give free places to the waiting list in order, skipping pairs that don't fit."""
    ctx.run("UPDATE bookings SET offered = 0 WHERE trip_id = ? AND offered > 0", trip.id)
    free = trip.free
    for booking in trip.waiting:
        if size(booking) <= free:
            free -= size(booking)
            _set_going(ctx, booking)
            mail.got_place(ctx, members.get(ctx, booking["member_id"]), trip,
                           booking["guest_name"])


def _send_offers(ctx, trip):
    """Email everyone waiting when there are more free places than they've heard of."""
    for booking in trip.waiting:
        if trip.free > booking["offered"]:
            mail.offer(ctx, members.get(ctx, booking["member_id"]), trip,
                       booking["guest_name"], trip.free)
        if trip.free != booking["offered"]:
            ctx.run("UPDATE bookings SET offered = ? WHERE id = ?", trip.free, booking["id"])


def _send_reminders(ctx, trip):
    if ctx.now < reminder_time(ctx, trip):
        return
    for booking in trip.going:
        new = ctx.run("INSERT OR IGNORE INTO reminders VALUES (?, ?, ?)",
                      trip.id, booking["member_id"], clock.show(trip.starts_at)).rowcount
        if new:
            mail.reminder(ctx, members.get(ctx, booking["member_id"]), trip,
                          booking["guest_name"])


def _send_empty_place_alert(ctx, trip):
    due = trip.starts_at - timedelta(hours=ctx.config.empty_place_alert_hours)
    if trip.empty_alert_sent or ctx.now < due or not trip.free:
        return
    for address in contact_addresses(ctx, trip.id):
        mail.empty_place(ctx, address, trip)
    ctx.run("UPDATE trips SET empty_alert_sent = 1 WHERE id = ?", trip.id)
