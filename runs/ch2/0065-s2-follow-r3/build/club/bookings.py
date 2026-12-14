"""The rules about who has a place and who is waiting.

Words used here:
  seats      what a booking takes up: 1, or 2 with a guest. A booking is never split.
  free       places not taken. Negative if an organiser has cut a trip's places.
  late       within late_window_hours of the start. Nobody is moved up automatically.
  contested  a place is free and someone waiting could accept it (only when late).

Every function that changes a booking finishes by calling settle(), which does
whatever now follows: moving people up or offering places, reminders and alerts.
"""

from datetime import datetime, time, timedelta

from . import mail, validate
from .clock import format_time, parse_time
from .errors import Refused

# Marks "the request did not mention a guest", as opposed to "remove the guest".
UNCHANGED = object()


# ---- Reading ---------------------------------------------------------------

def get_trip(ctx, trip_id):
    trip = ctx.db.execute("SELECT * FROM trips WHERE id = ?", (trip_id,)).fetchone()
    if not trip:
        raise Refused(404, "There is no such trip")
    return trip


def on_trip(ctx, trip_id, status=None):
    """Bookings with their member's details, earliest first."""
    rows = ctx.db.execute(
        "SELECT b.*, m.name, m.phone, m.email FROM bookings b "
        "JOIN members m ON m.id = b.member_id WHERE b.trip_id = ? ORDER BY b.queued",
        (trip_id,),
    ).fetchall()
    return [row for row in rows if status in (None, row["status"])]


def seats(booking):
    return 2 if booking["guest_name"] else 1


def places_taken(ctx, trip_id):
    return sum(seats(b) for b in on_trip(ctx, trip_id, "going"))


def free_places(ctx, trip):
    return trip["places"] - places_taken(ctx, trip["id"])


def is_contested(ctx, trip):
    free = free_places(ctx, trip)
    return any(seats(b) <= free for b in on_trip(ctx, trip["id"], "waiting"))


def status_of(ctx, trip_id, member_id):
    """{'status': 'going'} or {'status': 'waiting', 'position': n}, or None."""
    for booking in on_trip(ctx, trip_id, "going"):
        if booking["member_id"] == member_id:
            return {"status": "going"}
    for position, booking in enumerate(on_trip(ctx, trip_id, "waiting"), 1):
        if booking["member_id"] == member_id:
            return {"status": "waiting", "position": position}
    return None


def find(ctx, trip_id, member_id):
    return ctx.db.execute(
        "SELECT * FROM bookings WHERE trip_id = ? AND member_id = ?", (trip_id, member_id)
    ).fetchone()


def has_started(ctx, trip):
    return ctx.now >= parse_time(trip["starts_at"])


def upcoming_trip_ids(ctx):
    rows = ctx.db.execute(
        "SELECT id FROM trips WHERE NOT cancelled AND starts_at > ?", (format_time(ctx.now),)
    )
    return [row["id"] for row in rows]


# ---- Member actions --------------------------------------------------------

def _open_trip(ctx, trip_id):
    trip = get_trip(ctx, trip_id)
    if trip["cancelled"]:
        raise Refused(409, "This trip has been cancelled")
    if has_started(ctx, trip):
        raise Refused(409, "This trip has already started")
    return trip


def sign_up(ctx, trip_id, member, guest_name=UNCHANGED, by_organiser=False):
    """Book a member on a trip, or change the guest on their existing booking."""
    trip = _open_trip(ctx, trip_id)
    if guest_name is not UNCHANGED:
        guest_name = validate.text(guest_name, "guest_name", 100, required=False) or None

    booking = find(ctx, trip_id, member["id"])
    if booking:
        if guest_name is not UNCHANGED and guest_name != booking["guest_name"]:
            _change_guest(ctx, trip, member, booking, guest_name, by_organiser)
    else:
        _new_booking(ctx, trip, member, None if guest_name is UNCHANGED else guest_name,
                     by_organiser)
    settle(ctx, trip_id)
    return status_of(ctx, trip_id, member["id"])


def _check_room_for_guest(trip):
    if trip["places"] < 2:
        raise Refused(409, "This trip has only one place, so guests cannot come")


def _new_booking(ctx, trip, member, guest_name, by_organiser):
    if guest_name:
        _check_room_for_guest(trip)
    needed = 2 if guest_name else 1
    # Someone new may not take a place ahead of people who have been offered it.
    going = needed <= free_places(ctx, trip) and not is_contested(ctx, trip)
    ctx.db.execute(
        "INSERT INTO bookings (trip_id, member_id, status, guest_name, queued) "
        "VALUES (?, ?, ?, ?, (SELECT COALESCE(MAX(queued), 0) + 1 FROM bookings))",
        (trip["id"], member["id"], "going" if going else "waiting", guest_name),
    )
    who = "An organiser has signed you up" if by_organiser else "You have signed up"
    with_guest = f" with your guest {guest_name}" if guest_name else ""
    if going:
        mail.about_trip(ctx, member, trip, "signup", "You have a place",
                        f"{who}{with_guest}. You have a place.")
    else:
        mail.about_trip(ctx, member, trip, "waiting", "You are on the waiting list",
                        f"{who}{with_guest}. The trip has no place for you yet, so you are "
                        "on the waiting list.")


def _change_guest(ctx, trip, member, booking, guest_name, by_organiser):
    adding = guest_name and not booking["guest_name"]
    if adding:
        _check_room_for_guest(trip)
        # A waiting booking simply becomes a pair and keeps its turn. Someone with a
        # place needs a second one that nobody waiting could take.
        if booking["status"] == "going" and (
            free_places(ctx, trip) < 1 or is_contested(ctx, trip)
        ):
            raise Refused(409, "There is no place free for a guest. Your own place is unchanged.")
    ctx.db.execute(
        "UPDATE bookings SET guest_name = ? WHERE trip_id = ? AND member_id = ?",
        (guest_name, trip["id"], member["id"]),
    )
    who = "An organiser" if by_organiser else "You"
    verb = "has" if by_organiser else "have"
    change = f"set your guest to {guest_name}" if guest_name else "removed your guest"
    mail.about_trip(ctx, member, trip, "guest", "Your guest has changed",
                    f"{who} {verb} {change}.")


def drop_out(ctx, trip_id, member, by_organiser=False):
    trip = _open_trip(ctx, trip_id)
    if not find(ctx, trip_id, member["id"]):
        raise Refused(409, "Not signed up for this trip")
    _delete(ctx, trip_id, member["id"])
    message = ("An organiser has taken you off this trip."
               if by_organiser else "You have dropped out of this trip.")
    mail.about_trip(ctx, member, trip, "dropout", "You are no longer on the trip", message)
    settle(ctx, trip_id)


def accept(ctx, trip_id, member, by_organiser=False):
    """Take a free place from the waiting list. First to ask gets it."""
    trip = _open_trip(ctx, trip_id)
    booking = find(ctx, trip_id, member["id"])
    if not booking:
        raise Refused(409, "Not on the waiting list for this trip")
    if booking["status"] == "waiting":
        free = free_places(ctx, trip)
        if seats(booking) > free:
            if free == 1:
                raise Refused(409, "Only one place is free. To take it alone, remove your guest "
                                   "first. You are still on the waiting list.")
            raise Refused(409, "Sorry, the place has gone. You are still on the waiting list.")
        _set_going(ctx, trip_id, member["id"])
        who = "An organiser has accepted a place for you" if by_organiser else "You accepted"
        mail.about_trip(ctx, member, trip, "accepted", "You have a place",
                        f"{who}. You have a place.")
        settle(ctx, trip_id)
    return {"status": "going"}


def release_future_places(ctx, member_id):
    """Take a removed member off every trip that has not started."""
    rows = ctx.db.execute(
        "SELECT t.id FROM bookings b JOIN trips t ON t.id = b.trip_id "
        "WHERE b.member_id = ? AND t.starts_at > ?",
        (member_id, format_time(ctx.now)),
    ).fetchall()
    for row in rows:
        _delete(ctx, row["id"], member_id)
        settle(ctx, row["id"])


def _delete(ctx, trip_id, member_id):
    ctx.db.execute(
        "DELETE FROM bookings WHERE trip_id = ? AND member_id = ?", (trip_id, member_id)
    )


def _set_going(ctx, trip_id, member_id):
    ctx.db.execute(
        "UPDATE bookings SET status = 'going', offered = 0 WHERE trip_id = ? AND member_id = ?",
        (trip_id, member_id),
    )


# ---- What follows from a change, or from time passing -----------------------

def settle(ctx, trip_id):
    """Bring a trip up to date. Safe to call at any time, any number of times."""
    trip = get_trip(ctx, trip_id)
    if trip["cancelled"] or has_started(ctx, trip):
        return
    until_start = parse_time(trip["starts_at"]) - ctx.now
    if until_start <= timedelta(hours=ctx.config.late_window_hours):
        _offer_places(ctx, trip)
    else:
        _move_up(ctx, trip)
    _send_reminders(ctx, trip)
    if until_start <= timedelta(hours=ctx.config.empty_place_alert_hours):
        _alert_empty_places(ctx, trip)


def _move_up(ctx, trip):
    """Give free places to the waiting list in order, passing over pairs that don't fit."""
    ctx.db.execute("UPDATE bookings SET offered = 0 WHERE trip_id = ?", (trip["id"],))
    free = free_places(ctx, trip)
    for booking in on_trip(ctx, trip["id"], "waiting"):
        if seats(booking) <= free:
            free -= seats(booking)
            _set_going(ctx, trip["id"], booking["member_id"])
            mail.about_trip(ctx, booking, trip, "promoted", "You now have a place",
                            "A place came free and it is yours. You are no longer on the "
                            "waiting list. If you can't come, please drop out.")


def _offer_places(ctx, trip):
    """Tell everyone waiting who could take a free place, once each time one opens."""
    free = free_places(ctx, trip)
    for booking in on_trip(ctx, trip["id"], "waiting"):
        fits = seats(booking) <= free
        if fits and not booking["offered"]:
            mail.about_trip(ctx, booking, trip, "offer", "A place is free",
                            "A place is free. The first person on the waiting list to accept "
                            "it gets it, so log in and accept if you want to come.")
        if fits != bool(booking["offered"]):
            ctx.db.execute(
                "UPDATE bookings SET offered = ? WHERE trip_id = ? AND member_id = ?",
                (fits, trip["id"], booking["member_id"]),
            )


def reminder_time(ctx, trip):
    """reminder_hour, club time, reminder_days before the day of the trip."""
    start = parse_time(trip["starts_at"]).astimezone(ctx.config.zone)
    day = start.date() - timedelta(days=ctx.config.reminder_days)
    return datetime.combine(day, time(ctx.config.reminder_hour), tzinfo=ctx.config.zone)


def _send_reminders(ctx, trip):
    if ctx.now < reminder_time(ctx, trip):
        return
    for booking in on_trip(ctx, trip["id"], "going"):
        first_time = ctx.db.execute(
            "INSERT OR IGNORE INTO reminders_sent (trip_id, member_id) VALUES (?, ?)",
            (trip["id"], booking["member_id"]),
        ).rowcount
        if first_time:
            guest = f" Your guest {booking['guest_name']} has a place too." \
                if booking["guest_name"] else ""
            mail.about_trip(ctx, booking, trip, "reminder", "Reminder",
                            f"This is a reminder that you have a place.{guest} If you can't "
                            "come, please drop out so someone else can.")


def _alert_empty_places(ctx, trip):
    free = free_places(ctx, trip)
    if free <= 0 or trip["empty_alert_sent"]:
        return
    contacts = [row["email"] for row in ctx.db.execute(
        "SELECT m.email FROM trip_contacts c JOIN members m ON m.id = c.member_id "
        "WHERE c.trip_id = ? AND m.active", (trip["id"],))]
    recipients = contacts or [ctx.config.club_contact]
    waiting = len(on_trip(ctx, trip["id"], "waiting"))
    for recipient in filter(None, recipients):
        mail.empty_places(ctx, recipient, trip, free, waiting)
    ctx.db.execute("UPDATE trips SET empty_alert_sent = 1 WHERE id = ?", (trip["id"],))
