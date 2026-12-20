"""Places, guests and the waiting list.

The rules:
* First come, first served. A member and their guest go or wait together.
* Until the late window, free places go automatically to the first people waiting
  who fit; a pair that does not fit is passed over but keeps its spot.
* In the late window nothing is automatic: everyone waiting is offered a free
  place and the first to accept gets it (without their guest if only one is free).
* The service never takes a place away, even if a trip is over-full.
* Sign-ups may close some hours before the start: no new bookings or added guests,
  by members or organisers. Everything else carries on as above.
* A trip may limit how many bookings wait (a pair is one booking). When the list
  is that long, a sign-up that would have to wait is refused. Lowering the limit
  removes nobody.
"""
from datetime import timedelta

from . import clock, members, trips
from .errors import Refused, invalid


def for_trip(app, trip_id):
    """Bookings in the order people joined, with the member's details."""
    return app.db.execute(
        "SELECT b.*, m.name, m.email, m.phone FROM bookings b"
        " JOIN members m ON m.id = b.member_id WHERE b.trip_id = ? ORDER BY b.id",
        (trip_id,)).fetchall()


def find(app, trip_id, member_id):
    return next((b for b in for_trip(app, trip_id) if b["member_id"] == member_id), None)


def size(booking):
    return 2 if booking["guest_name"] else 1


def places_taken(booked):
    return sum(size(b) for b in booked if b["status"] == "going")


def free_places(app, trip):
    return trip["places"] - places_taken(for_trip(app, trip["id"]))


def waiting(app, trip_id):
    return [b for b in for_trip(app, trip_id) if b["status"] == "waiting"]


def is_late(app, trip):
    window = timedelta(hours=app.config.late_window_hours)
    return app.clock.now() >= clock.parse(trip["starts_at"]) - window


def is_open(app, trip):
    return not trip["cancelled"] and trip["starts_at"] > app.now_text()


def require_signups_open(app, trip):
    hours = app.config.signup_closes_hours
    left = clock.parse(trip["starts_at"]) - app.clock.now()
    if hours and left.total_seconds() / 3600 < hours:
        raise Refused(409, "signups_closed", "Sign-ups for this trip have closed.")


def standing(app, trip, member_id, offers=False):
    """Where a member stands. With `offers`, shows "offered" when they could accept."""
    queue = [b["member_id"] for b in waiting(app, trip["id"])]
    if member_id in queue:
        if offers and is_open(app, trip) and is_late(app, trip) and free_places(app, trip) > 0:
            return {"status": "offered"}
        return {"status": "waiting", "position": queue.index(member_id) + 1}
    return {"status": "going" if find(app, trip["id"], member_id) else "none"}


# --- mail ---

def reply_to(app, trip_id):
    rows = app.db.execute(
        "SELECT m.email FROM contacts c JOIN members m ON m.id = c.member_id"
        " WHERE c.trip_id = ? AND m.active = 1 AND m.organiser = 1 ORDER BY m.id", (trip_id,))
    return [row["email"] for row in rows] or [members.club_contact(app)]


def mail_member(app, kind, trip, booking, **extra):
    values = {
        "name": booking["name"], "trip_title": trip["title"],
        "trip_time": clock.club_time(trip["starts_at"], app.config.tz),
        "guest_name": booking["guest_name"] or "none", **extra}
    app.mailer.queue(kind, booking["email"], values, reply_to=reply_to(app, trip["id"]),
                     trip=trip, member_id=booking["member_id"])


def mail_contacts_of_late_dropout(app, trip, dropped_name):
    queue = "\n".join(
        f"{n}. {b['name']}, {b['phone'] or 'no phone number'}"
        + (" (with a guest)" if b["guest_name"] else "")
        for n, b in enumerate(waiting(app, trip["id"]), 1)) or "Nobody is waiting."
    contacts = reply_to(app, trip["id"])
    for address in contacts:
        contact = members.find_by_email(app, address)
        app.mailer.queue("late_dropout", address, {
            "name": contact["name"] if contact else "organiser", "trip_title": trip["title"],
            "trip_time": clock.club_time(trip["starts_at"], app.config.tz),
            "dropped_name": dropped_name, "waiting_list": queue},
            reply_to=contacts, trip=trip)


# --- moving the waiting list ---

def reconcile(app, trip, freed=False):
    """Deal with free places. `freed` means one has just become free, so in the late
    window everyone waiting is told, even if they were told about an earlier one."""
    if not is_open(app, trip):
        return
    free = free_places(app, trip)
    if not is_late(app, trip):
        for booking in waiting(app, trip["id"]):
            if size(booking) <= free:
                free -= size(booking)
                _give_place(app, trip, booking)
                members.record(app, None, "promoted", booking_member(app, booking), trip["id"])
    elif free > 0:
        for booking in waiting(app, trip["id"]):
            if freed or not booking["offered"]:
                app.db.execute("UPDATE bookings SET offered = 1 WHERE id = ?", (booking["id"],))
                mail_member(app, "offer", trip, booking)
    if free <= 0:
        app.db.execute("UPDATE bookings SET offered = 0 WHERE trip_id = ?", (trip["id"],))


def booking_member(app, booking):
    return members.get(app, booking["member_id"])


def _give_place(app, trip, booking):
    app.db.execute("UPDATE bookings SET status = 'going', offered = 0 WHERE id = ?",
                   (booking["id"],))
    mail_member(app, "promoted", trip, find(app, trip["id"], booking["member_id"]))


def run_timed_work(app):
    upcoming = app.db.execute(
        "SELECT * FROM trips WHERE cancelled = 0 AND starts_at > ?", (app.now_text(),)).fetchall()
    for trip in upcoming:
        reconcile(app, trip)
        send_due_reminders(app, trip)


def send_due_reminders(app, trip):
    """Each person with a place gets one reminder, straight away if they got the
    place after the usual time."""
    if app.clock.now() < clock.reminder_due(trip["starts_at"], app.config):
        return
    for booking in for_trip(app, trip["id"]):
        if booking["status"] != "going":
            continue
        new = app.db.execute("INSERT OR IGNORE INTO reminders VALUES (?, ?)",
                             (trip["id"], booking["member_id"])).rowcount
        if new:
            mail_member(app, "reminder", trip, booking)


# --- what members (or organisers for them) do ---

def _open_trip(app, trip_id):
    trip = trips.get(app, trip_id)
    trips.require_open(app, trip)
    return trip


def sign_up(app, actor, member, trip_id, guest_name):
    trip = _open_trip(app, trip_id)
    if guest_name is not None:
        guest_name = members.clean_text(guest_name, "guest_name")
    existing = find(app, trip_id, member["id"])
    if existing:
        if guest_name is not None and guest_name != existing["guest_name"]:
            if not existing["guest_name"]:  # one more person; renaming a guest is not
                require_signups_open(app, trip)
            _set_guest(app, actor, member, trip, existing, guest_name)
        return standing(app, trip, member["id"])
    require_signups_open(app, trip)
    if guest_name and not app.config.guest_limit:
        raise Refused(409, "guests_not_allowed", "Guests are not allowed.")

    needed = 2 if guest_name else 1
    # In the late window a free place is for those already waiting to accept first.
    queued_first = is_late(app, trip) and waiting(app, trip_id)
    status = "going" if free_places(app, trip) >= needed and not queued_first else "waiting"
    limit = trip["reserve_limit"]
    if status == "waiting" and limit is not None and len(waiting(app, trip_id)) >= limit:
        raise Refused(409, "waiting_list_full",
                      "This trip is full and is not taking any more names on the waiting list."
                      if not limit else "The waiting list for this trip is full.")
    app.db.execute(
        "INSERT INTO bookings (trip_id, member_id, status, guest_name) VALUES (?, ?, ?, ?)",
        (trip_id, member["id"], status, guest_name))
    members.record(app, actor, "signed_up", member, trip_id)
    result = standing(app, trip, member["id"])
    mail_member(app, "signed_up" if status == "going" else "waiting", trip,
                find(app, trip_id, member["id"]), position=result.get("position"))
    reconcile(app, trip)
    return result


def _set_guest(app, actor, member, trip, booking, guest_name):
    """Add or rename the guest of an existing booking."""
    if not booking["guest_name"]:
        if not app.config.guest_limit:
            raise Refused(409, "guests_not_allowed", "Guests are not allowed.")
        free = free_places(app, trip)
        late = is_late(app, trip)
        wanted = any(late or size(b) <= free for b in waiting(app, trip["id"]))
        if booking["status"] == "waiting" or free < 1 or wanted:
            raise Refused(409, "no_place_free",
                          "There is no place free for a guest. Your booking is unchanged.")
    app.db.execute("UPDATE bookings SET guest_name = ? WHERE id = ?", (guest_name, booking["id"]))
    action = "guest_changed" if booking["guest_name"] else "guest_added"
    members.record(app, actor, action, member, trip["id"])
    mail_member(app, "guest_changed", trip, find(app, trip["id"], member["id"]))
    reconcile(app, trip)


def remove_guest(app, actor, member, trip_id):
    trip = _open_trip(app, trip_id)
    booking = find(app, trip_id, member["id"])
    if booking and booking["guest_name"]:
        app.db.execute("UPDATE bookings SET guest_name = NULL WHERE id = ?", (booking["id"],))
        members.record(app, actor, "guest_removed", member, trip_id)
        mail_member(app, "guest_changed", trip, find(app, trip_id, member["id"]))
        reconcile(app, trip, freed=booking["status"] == "going")
    return standing(app, trip, member["id"])


def drop_out(app, actor, member, trip_id):
    """Dropping out when not on the trip succeeds, so a second click is harmless."""
    trip = _open_trip(app, trip_id)
    booking = find(app, trip_id, member["id"])
    if booking:
        app.db.execute("DELETE FROM bookings WHERE id = ?", (booking["id"],))
        members.record(app, actor, "dropped_out", member, trip_id)
        mail_member(app, "dropped_out", trip, booking)
        had_place = booking["status"] == "going"
        if had_place and is_late(app, trip):
            mail_contacts_of_late_dropout(app, trip, booking["name"])
        reconcile(app, trip, freed=had_place)
    return {"status": "none"}


def accept(app, actor, member, trip_id):
    trip = _open_trip(app, trip_id)
    booking = find(app, trip_id, member["id"])
    if not booking:
        raise Refused(409, "not_waiting", "You are not on the waiting list for this trip.")
    if booking["status"] == "going":
        return {"status": "going"}
    free = free_places(app, trip)
    if not is_late(app, trip) or free < 1:
        raise Refused(409, "no_place_free",
                      "There is no place free to accept. You are still on the waiting list.")
    if size(booking) > free:
        app.db.execute("UPDATE bookings SET guest_name = NULL WHERE id = ?", (booking["id"],))
        members.record(app, actor, "guest_removed", member, trip_id)
    members.record(app, actor, "accepted", member, trip_id)
    _give_place(app, trip, booking)
    reconcile(app, trip)
    return {"status": "going"}


def release_all(app, member_id):
    """Free a removed member's places on trips that have not started, including
    cancelled ones, which may be reopened."""
    rows = app.db.execute(
        "SELECT t.* FROM trips t JOIN bookings b ON b.trip_id = t.id"
        " WHERE b.member_id = ? AND t.starts_at > ?",
        (member_id, app.now_text())).fetchall()
    for trip in rows:
        had_place = find(app, trip["id"], member_id)["status"] == "going"
        app.db.execute("DELETE FROM bookings WHERE trip_id = ? AND member_id = ?",
                       (trip["id"], member_id))
        reconcile(app, trip, freed=had_place)
