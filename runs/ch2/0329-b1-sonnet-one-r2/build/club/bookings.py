"""Places and the waiting list.

The rules, in short:
- first come, first served; a member and guest go or wait together;
- until the late window, settle() hands free places to the first people waiting
  who fit;
- inside it, everyone waiting who fits is told, and the first to accept gets it.
"""
from datetime import datetime, time, timedelta

from . import clock, notify, validate
from .errors import Refused


def size(booking):
    return 2 if booking["guest_name"] else 1


def of(app, trip_id, status=None):
    """A trip's bookings in waiting-list order."""
    rows = app.db.all("SELECT * FROM bookings WHERE trip_id = ? ORDER BY id", trip_id)
    return [r for r in rows if status is None or r["status"] == status]


def find(app, trip_id, member_id):
    return app.db.one("SELECT * FROM bookings WHERE trip_id = ? AND member_id = ?",
                      trip_id, member_id)


def places_taken(app, trip_id):
    return sum(size(b) for b in of(app, trip_id, "going"))


def free_places(app, trip):
    return trip["places"] - places_taken(app, trip["id"])


def has_started(app, trip):
    return app.now() >= trip["starts_at"]


def in_late_window(app, trip):
    window = timedelta(hours=app.settings.late_window_hours)
    return app.clock.now() >= clock.parse(trip["starts_at"]) - window


def is_offered(app, trip, booking):
    return (booking["status"] == "waiting" and not trip["cancelled"]
            and not has_started(app, trip) and in_late_window(app, trip)
            and size(booking) <= free_places(app, trip))


def position(app, booking):
    return 1 + [b["member_id"] for b in of(app, booking["trip_id"], "waiting")].index(
        booking["member_id"])


def standing(app, trip_id, member_id):
    booking = find(app, trip_id, member_id)
    if booking is None:
        return {"status": "none"}
    if booking["status"] == "going":
        return {"status": "going"}
    return {"status": "waiting", "position": position(app, booking)}


def _someone_waiting_could_use(app, trip):
    free = free_places(app, trip)
    return any(size(b) <= free for b in of(app, trip["id"], "waiting"))


def _give_place(app, booking):
    app.db.run("UPDATE bookings SET status = 'going', offered = 0 WHERE id = ?", booking["id"])
    app.mail.withdraw(("offer",), booking["trip_id"], booking["member_id"])


def settle(app, trip):
    """Pass free places on, then send any reminders that are due. Safe to repeat."""
    if trip["cancelled"] or has_started(app, trip):
        return
    late = in_late_window(app, trip)
    if not late:
        for booking in of(app, trip["id"], "waiting"):
            if size(booking) <= free_places(app, trip):
                _give_place(app, booking)
                notify.member(app, "promoted", trip, booking["member_id"])
    for booking in of(app, trip["id"], "waiting"):
        offered = late and size(booking) <= free_places(app, trip)
        if offered == bool(booking["offered"]):
            continue
        app.db.run("UPDATE bookings SET offered = ? WHERE id = ?", int(offered), booking["id"])
        if offered:
            notify.member(app, "offer", trip, booking["member_id"],
                          status="on the waiting list", guest_name=booking["guest_name"])
        else:
            app.mail.withdraw(("offer",), trip["id"], booking["member_id"])
    send_reminders(app, trip)


def reminder_time(app, trip):
    """reminder_hour club time, reminder_days before the trip's local date."""
    zone = app.settings.timezone
    day = clock.parse(trip["starts_at"]).astimezone(zone).date()
    day -= timedelta(days=app.settings.reminder_days)
    return datetime.combine(day, time(app.settings.reminder_hour), tzinfo=zone)


def send_reminders(app, trip):
    """Once per member and start time, to those with a place."""
    if app.clock.now() < reminder_time(app, trip):
        return
    due = app.db.all(
        "SELECT member_id FROM bookings b WHERE trip_id = ? AND status = 'going' AND NOT EXISTS"
        " (SELECT 1 FROM reminders r WHERE r.trip_id = b.trip_id AND r.member_id = b.member_id)"
        " ORDER BY id", trip["id"])
    for row in due:
        app.db.run("INSERT INTO reminders (trip_id, member_id) VALUES (?, ?)",
                   trip["id"], row["member_id"])
        notify.member(app, "reminder", trip, row["member_id"])


def settle_all(app):
    for trip in app.db.all("SELECT * FROM trips WHERE cancelled = 0 AND starts_at > ?"
                           " ORDER BY starts_at, id", app.now()):
        settle(app, trip)


def require_open(app, trip):
    if trip["cancelled"]:
        raise Refused("trip_cancelled", "This trip has been cancelled.")
    if has_started(app, trip):
        raise Refused("trip_started", "This trip has already started.")


def _guest_name(app, data):
    if data.get("guest_name") is None:
        return None
    name = validate.line(data["guest_name"], "guest's name")
    if app.settings.guest_limit < 1:
        raise Refused("guest_limit", "Guests can't be brought on trips at the moment.")
    return name


def sign_up(app, actor, trip, member_id, data):
    require_open(app, trip)
    booking = find(app, trip["id"], member_id)
    if booking and data.get("guest_name") in (None, booking["guest_name"]):
        return standing(app, trip["id"], member_id)     # signing up twice is fine
    guest = _guest_name(app, data)
    if booking:
        if guest != booking["guest_name"]:
            _add_guest(app, actor, trip, booking, guest)
        return standing(app, trip["id"], member_id)

    # A newcomer can't jump past someone waiting who could use the free place.
    fits = (2 if guest else 1) <= free_places(app, trip)
    status = "going" if fits and not _someone_waiting_could_use(app, trip) else "waiting"
    app.db.run("INSERT INTO bookings (trip_id, member_id, status, guest_name) VALUES (?, ?, ?, ?)",
               trip["id"], member_id, status, guest)
    app.record(actor, "signup", member_id=member_id, trip_id=trip["id"])
    result = standing(app, trip["id"], member_id)
    notify.member(app, "signup" if status == "going" else "waiting", trip, member_id,
                  position=result.get("position"))
    if status == "going" and in_late_window(app, trip):
        notify.organisers(app, trip, member_id, "taken a place on")
    settle(app, trip)
    return standing(app, trip["id"], member_id)


def _add_guest(app, actor, trip, booking, guest):
    if booking["guest_name"]:
        raise Refused("guest_limit", "Only one guest per member. Remove your guest first "
                                     "if someone else is coming instead.")
    # Someone with a place needs a second free one that nobody waiting can use.
    # Someone waiting keeps their spot and now needs two places.
    if booking["status"] == "going" and (
            free_places(app, trip) < 1 or _someone_waiting_could_use(app, trip)):
        raise Refused("trip_full", "There's no place for a guest. Your own booking is unchanged.")
    app.db.run("UPDATE bookings SET guest_name = ? WHERE id = ?", guest, booking["id"])
    app.record(actor, "guest_added", member_id=booking["member_id"], trip_id=trip["id"])
    notify.member(app, "guest", trip, booking["member_id"])
    settle(app, trip)


def remove_guest(app, actor, trip, member_id):
    require_open(app, trip)
    booking = find(app, trip["id"], member_id)
    if booking and booking["guest_name"]:
        app.db.run("UPDATE bookings SET guest_name = NULL WHERE id = ?", booking["id"])
        app.record(actor, "guest_removed", member_id=member_id, trip_id=trip["id"])
        notify.member(app, "guest", trip, member_id)
        if booking["status"] == "going" and in_late_window(app, trip):
            notify.organisers(app, trip, member_id, "removed their guest from")
        settle(app, trip)
    return standing(app, trip["id"], member_id)


def _remove(app, actor, trip, booking):
    member_id = booking["member_id"]
    app.db.run("DELETE FROM bookings WHERE id = ?", booking["id"])
    app.mail.withdraw(("reminder", "offer"), trip["id"], member_id)
    app.record(actor, "dropout", member_id=member_id, trip_id=trip["id"])
    if booking["status"] == "going" and in_late_window(app, trip):
        notify.organisers(app, trip, member_id, "dropped out of")


def drop_out(app, actor, trip, member_id):
    require_open(app, trip)
    booking = find(app, trip["id"], member_id)
    if booking:     # dropping out twice is fine
        _remove(app, actor, trip, booking)
        notify.member(app, "dropout", trip, member_id, status="no longer on this trip")
        settle(app, trip)
    return {"status": "none"}


def release_all(app, actor, member_id):
    """Free a switched-off member's places on future trips, without emailing them."""
    for trip in app.db.all("SELECT * FROM trips WHERE cancelled = 0 AND starts_at > ?", app.now()):
        booking = find(app, trip["id"], member_id)
        if booking:
            _remove(app, actor, trip, booking)
            settle(app, trip)


def accept(app, actor, trip, member_id):
    require_open(app, trip)
    booking = find(app, trip["id"], member_id)
    if booking is None:
        raise Refused("place_gone", "You're not on the waiting list for this trip.")
    if booking["status"] == "waiting":
        if not is_offered(app, trip, booking):
            raise Refused("place_gone", "Sorry, there's no place to take now. "
                                        "You're still on the waiting list.")
        _give_place(app, booking)
        app.record(actor, "accept", member_id=member_id, trip_id=trip["id"])
        notify.member(app, "signup", trip, member_id)
        notify.organisers(app, trip, member_id, "taken a place on")
        settle(app, trip)
    return standing(app, trip["id"], member_id)
