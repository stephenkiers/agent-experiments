"""Places and waiting lists.

Outside the last `late_window_hours` before a trip, a free place goes straight to
the first person waiting who fits (a member with a guest needs two). Inside that
window nothing is handed out: everyone waiting is emailed and the first to accept
gets the place.
"""

import logging
from datetime import datetime, timedelta

from . import fields, notices
from .fields import Refused

UPCOMING = "starts_at > ? AND NOT cancelled"


# --- reading ---------------------------------------------------------------

def find_trip(app, trip_id):
    trip = app.db.one("SELECT * FROM trips WHERE id = ?", trip_id)
    if trip is None:
        raise Refused(404, "no_such_trip", "There is no trip with that number.")
    return trip


def entries(app, trip_id, status=None):
    """Bookings with their members' details, in the order people joined."""
    rows = app.db.all(
        "SELECT b.*, m.name, m.phone, m.email FROM bookings b JOIN members m ON m.id = b.member_id"
        " WHERE b.trip_id = ? ORDER BY b.id", trip_id)
    return [row for row in rows if status in (None, row["status"])]


def booking_of(app, trip_id, member_id):
    return app.db.one(
        "SELECT * FROM bookings WHERE trip_id = ? AND member_id = ?", trip_id, member_id)


def size(booking):
    return 2 if booking["guest_name"] else 1


def places_taken(app, trip_id):
    return sum(size(entry) for entry in entries(app, trip_id, "going"))


def free_places(app, trip):
    """Can be negative, if an organiser has cut the number of places."""
    return trip["places"] - places_taken(app, trip["id"])


def started(app, trip):
    return app.clock.now() >= trip["starts_at"]


def in_late_window(app, trip):
    hours = app.settings.late_window_hours
    return trip["starts_at"] - hours * 3600 <= app.clock.now() < trip["starts_at"]


def signups_closed(app, trip):
    """True once it is too late to add anyone. 0 hours means open until the start."""
    hours = app.settings.signup_closes_hours
    return hours > 0 and trip["starts_at"] - app.clock.now() < hours * 3600


def offer_open(app, trip):
    return not trip["cancelled"] and in_late_window(app, trip) and free_places(app, trip) > 0


def standing(app, trip_id, member_id):
    """Where a member stands: the reply to signing up, dropping out and so on."""
    booking = booking_of(app, trip_id, member_id)
    if booking is None:
        return {"status": "none"}
    if booking["status"] == "going":
        return {"status": "going"}
    waiting = [entry["member_id"] for entry in entries(app, trip_id, "waiting")]
    return {"status": "waiting", "position": waiting.index(member_id) + 1}


def check_open(app, trip):
    if started(app, trip):
        raise Refused(409, "trip_started", "This trip has already started.")
    if trip["cancelled"]:
        raise Refused(409, "trip_cancelled", "This trip has been cancelled.")


# --- what happens by itself ------------------------------------------------

def reconcile(app, trip_id):
    """Bring a trip up to date: hand out or offer free places, then send due reminders."""
    trip = find_trip(app, trip_id)
    if trip["cancelled"] or started(app, trip):
        return
    if in_late_window(app, trip):
        _offer(app, trip)
    else:
        _promote(app, trip)
    _remind(app, trip)


def reconcile_upcoming(app):
    with app.db.transaction():
        ids = [row["id"] for row in app.db.all(
            f"SELECT id FROM trips WHERE {UPCOMING}", app.clock.now())]
    for trip_id in ids:
        try:
            with app.db.transaction():
                reconcile(app, trip_id)
        except Exception:
            logging.exception("Timed work failed for trip %s", trip_id)


def _promote(app, trip):
    free = free_places(app, trip)
    for entry in entries(app, trip["id"], "waiting"):
        if size(entry) <= free:
            free -= size(entry)
            app.db.run("UPDATE bookings SET status = 'going' WHERE id = ?", entry["id"])
            notices.record(app, "promoted", member=entry, trip_id=trip["id"])
            _tell(app, "promoted", trip, entry, guest_name=entry["guest_name"] or "none")
    _set_announced(app, trip, 0)


def _set_announced(app, trip, free):
    if free != trip["announced_free"]:  # The timer comes through here often: write only changes.
        app.db.run("UPDATE trips SET announced_free = ? WHERE id = ?", free, trip["id"])


def _offer(app, trip):
    free = max(free_places(app, trip), 0)
    newly_freed = free > trip["announced_free"]
    for entry in entries(app, trip["id"], "waiting"):
        if free and (newly_freed or not entry["offered"]):
            app.db.run("UPDATE bookings SET offered = 1 WHERE id = ?", entry["id"])
            _tell(app, "offer", trip, entry)
    _set_announced(app, trip, free)


def _reminder_time(app, trip):
    zone = app.settings.zone
    day = datetime.fromtimestamp(trip["starts_at"], zone).date()
    day -= timedelta(days=app.settings.reminder_days)
    return datetime(day.year, day.month, day.day, app.settings.reminder_hour, tzinfo=zone)


def _remind(app, trip):
    if app.clock.now() < _reminder_time(app, trip).timestamp():
        return
    for entry in entries(app, trip["id"], "going"):
        first_time = app.db.run(
            "INSERT OR IGNORE INTO reminders VALUES (?, ?)", trip["id"], entry["member_id"])
        if first_time.rowcount:
            _tell(app, "reminder", trip, entry, guest_name=entry["guest_name"] or "none")


def _tell(app, kind, trip, member, **values):
    notices.tell_about_trip(app, kind, trip, member["email"], member["name"], **values)


# --- what people do --------------------------------------------------------
# `actor` is whoever is logged in; `member` is the person the booking is for.

def sign_up(app, actor, member, trip_id, guest_name):
    reconcile(app, trip_id)
    trip = find_trip(app, trip_id)
    check_open(app, trip)
    if not member["active"]:
        raise Refused(409, "member_removed", "That person is no longer a member.")
    guest = fields.text(guest_name, "guest name", required=False, limit=100) or None
    if guest and not app.settings.guest_limit:
        raise Refused(409, "guests_not_allowed", "Guests cannot be brought on trips.")
    booking = booking_of(app, trip_id, member["id"])
    # A new booking or an extra guest changes the numbers; a repeat or a renamed guest does not.
    adds_someone = booking is None or (guest and not booking["guest_name"])
    if adds_someone and signups_closed(app, trip):
        raise Refused(409, "signups_closed", "Sign-ups for this trip have closed.")
    if booking is None:
        _join(app, actor, member, trip, guest)
    elif guest and guest != booking["guest_name"]:
        _set_guest(app, actor, member, trip, booking, guest)
    reconcile(app, trip_id)
    return standing(app, trip_id, member["id"])


def _join(app, actor, member, trip, guest):
    needed = 2 if guest else 1
    # In the late window, people already waiting must get their chance to accept.
    queue_first = in_late_window(app, trip) and entries(app, trip["id"], "waiting")
    going = not queue_first and needed <= free_places(app, trip)
    if not going:
        _check_room_to_wait(app, trip)
    app.db.run(
        "INSERT INTO bookings (trip_id, member_id, status, guest_name) VALUES (?, ?, ?, ?)",
        trip["id"], member["id"], "going" if going else "waiting", guest)
    notices.record(app, "signed_up", actor, member, trip["id"])
    values = {"guest_name": guest or "none"}
    if not going:
        values["position"] = standing(app, trip["id"], member["id"])["position"]
    _tell(app, "signed_up" if going else "waiting", trip, member, **values)


def _check_room_to_wait(app, trip):
    limit = trip["reserve_limit"]
    if limit is None or len(entries(app, trip["id"], "waiting")) < limit:
        return
    if limit == 0:
        message = "There is no place free, and this trip has no waiting list."
    else:
        message = "There is no place free, and the waiting list is full."
    raise Refused(409, "waiting_list_full", message)


def _set_guest(app, actor, member, trip, booking, guest):
    """Add or rename the guest of someone already on the trip."""
    adding = not booking["guest_name"]
    if adding:
        someone_first = in_late_window(app, trip) and entries(app, trip["id"], "waiting")
        if booking["status"] != "going" or someone_first or free_places(app, trip) < 1:
            raise Refused(409, "no_place_free",
                          "There is no place free for a guest. Your booking has not changed.")
    app.db.run("UPDATE bookings SET guest_name = ? WHERE id = ?", guest, booking["id"])
    notices.record(app, "guest_added" if adding else "guest_changed", actor, member, trip["id"])
    _tell(app, "guest_changed", trip, member, guest_name=guest)


def remove_guest(app, actor, member, trip_id):
    trip = find_trip(app, trip_id)
    booking = booking_of(app, trip_id, member["id"])
    if booking and booking["guest_name"]:
        check_open(app, trip)
        _drop_guest(app, actor, member, trip, booking)
        reconcile(app, trip_id)
    return standing(app, trip_id, member["id"])


def _drop_guest(app, actor, member, trip, booking):
    app.db.run("UPDATE bookings SET guest_name = NULL WHERE id = ?", booking["id"])
    notices.record(app, "guest_removed", actor, member, trip["id"])
    _tell(app, "guest_changed", trip, member, guest_name="none")


def accept(app, actor, member, trip_id):
    trip = find_trip(app, trip_id)
    check_open(app, trip)
    booking = booking_of(app, trip_id, member["id"])
    if booking is None:
        raise Refused(409, "not_waiting", "You are not on the waiting list for this trip.")
    if booking["status"] == "waiting":
        if not offer_open(app, trip):
            raise Refused(409, "no_place_free",
                          "That place has gone. You are still on the waiting list.")
        # One free place is better filled than not: the member comes without the guest.
        if size(booking) > free_places(app, trip):
            _drop_guest(app, actor, member, trip, booking)
            booking = booking_of(app, trip_id, member["id"])
        app.db.run("UPDATE bookings SET status = 'going' WHERE id = ?", booking["id"])
        notices.record(app, "accepted", actor, member, trip_id)
        _tell(app, "promoted", trip, member, guest_name=booking["guest_name"] or "none")
        reconcile(app, trip_id)
    return standing(app, trip_id, member["id"])


def drop_out(app, actor, member, trip_id):
    """Succeeds without doing anything if the member is not on the trip."""
    trip = find_trip(app, trip_id)
    booking = booking_of(app, trip_id, member["id"])
    if booking:
        check_open(app, trip)
        _leave(app, actor, member, trip, booking)
        _tell(app, "dropped_out", trip, member)
        reconcile(app, trip_id)
    return {"status": "none"}


def release_all(app, member):
    """Take a removed member off every trip still to come, cancelled ones included."""
    trips = app.db.all("SELECT * FROM trips WHERE starts_at > ?", app.clock.now())
    for trip in trips:
        booking = booking_of(app, trip["id"], member["id"])
        if booking:
            _leave(app, None, member, trip, booking)
        reconcile(app, trip["id"])


def _leave(app, actor, member, trip, booking):
    app.db.run("DELETE FROM bookings WHERE id = ?", booking["id"])
    if actor:  # A removal is already in the history.
        notices.record(app, "dropped_out", actor, member, trip["id"])
    if booking["status"] == "going" and not trip["cancelled"] and in_late_window(app, trip):
        _warn_contacts(app, trip, member)


def _warn_contacts(app, trip, member):
    """A late drop-out: give the organisers what they need to phone round."""
    waiting = "\n".join(
        f"{number}. {entry['name']} {entry['phone'] or '(no phone number)'}"
        + (" (with a guest)" if entry["guest_name"] else "")
        for number, entry in enumerate(entries(app, trip["id"], "waiting"), 1))
    recipients = [(c["email"], c["name"]) for c in notices.contacts_of(app, trip["id"])]
    for address, name in recipients or [(notices.club_contact(app), "organiser")]:
        notices.tell_about_trip(app, "late_dropout", trip, address, name,
                                dropped_name=member["name"], waiting_list=waiting or "Nobody.")
