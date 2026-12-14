"""Places and waiting lists.

The rules, in one place:

* First come, first served. A booking takes one place, or two with a guest, and
  a member and guest are never split between going and waiting.
* Until the late window (the last `late_window_hours`), free places go to the
  waiting list at once. Someone who needs more places than are free is passed
  over but keeps their spot.
* In the late window nothing moves by itself. Everyone waiting is emailed and
  the first to accept gets the place; with one place and a guest, the member
  goes alone.

After any change to a trip, call `settle` to apply the last two.
"""

from . import validate
from .errors import Conflict
from .mail import drop_unsent


def size(booking):
    return 2 if booking["guest_name"] else 1


def get_trip(db, trip_id):
    return db.execute("SELECT * FROM trips WHERE id = ?", (trip_id,)).fetchone()


def get_booking(db, trip_id, member_id):
    return db.execute("SELECT * FROM bookings WHERE trip_id = ? AND member_id = ?",
                      (trip_id, member_id)).fetchone()


def waiting_list(db, trip_id):
    return db.execute("SELECT * FROM bookings WHERE trip_id = ? AND status = 'waiting' ORDER BY id",
                      (trip_id,)).fetchall()


def places_taken(db, trip_id):
    return db.execute(
        "SELECT COALESCE(SUM(1 + (guest_name IS NOT NULL)), 0) FROM bookings"
        " WHERE trip_id = ? AND status = 'going'", (trip_id,)).fetchone()[0]


def free_places(db, trip):
    """Negative if an organiser has reduced the places below those going."""
    return trip["places"] - places_taken(db, trip["id"])


def position(db, booking):
    return db.execute(
        "SELECT COUNT(*) FROM bookings WHERE trip_id = ? AND status = 'waiting' AND id <= ?",
        (booking["trip_id"], booking["id"])).fetchone()[0]


def in_late_window(app, trip):
    now = app.now()
    return trip["starts_at"] - app.config.late_window_hours * 3600 <= now < trip["starts_at"]


def can_accept(app, db, trip, booking):
    return bool(booking and booking["status"] == "waiting" and not trip["cancelled"]
                and in_late_window(app, trip) and free_places(db, trip) > 0)


def check_open(app, trip):
    if trip["cancelled"]:
        raise Conflict("trip_cancelled", "This trip has been cancelled.")
    if app.now() >= trip["starts_at"]:
        raise Conflict("trip_started", "This trip has already started.")


# --- emails ---------------------------------------------------------------

def reply_addresses(app, db, trip_id):
    """The trip's contacts, or the club address if there are none."""
    rows = db.execute(
        "SELECT m.email FROM contacts c JOIN members m ON m.id = c.member_id"
        " WHERE c.trip_id = ? AND m.active = 1 ORDER BY m.id", (trip_id,))
    return [row["email"] for row in rows] or [a for a in [app.config.club_contact] if a]


def send(app, db, kind, trip, booking, *, by_organiser=False, **extra):
    """Email the member who holds `booking` about their trip."""
    member = db.execute("SELECT * FROM members WHERE id = ?", (booking["member_id"],)).fetchone()
    if not member["active"]:
        return
    guest = booking["guest_name"]
    if not guest:
        guest_line = ""
    elif kind == "free_place":
        guest_line = (f"You are booked with a guest ({guest}). If only one place is free when you "
                      "accept, you take it on your own and your guest comes off the booking.")
    else:
        guest_line = f"Your guest: {guest}."
    values = {
        "name": member["name"],
        "title": trip["title"],
        "starts_at": app.when(trip["starts_at"]),
        "guest_line": guest_line,
        "organiser_note": "An organiser made this change for you." if by_organiser else "",
        **extra,
    }
    app.mailer.queue(
        db, kind, member["email"], values,
        reply_to=reply_addresses(app, db, trip["id"]),
        about_member_id=member["id"], booking_id=booking["id"],
        expires_at=trip["starts_at"] if kind in ("reminder", "free_place") else None)


def confirm(app, db, trip, booking, by_organiser):
    """Tell a member where they now stand."""
    if booking["status"] == "going":
        send(app, db, "going", trip, booking, by_organiser=by_organiser)
    else:
        send(app, db, "waiting", trip, booking, by_organiser=by_organiser,
             position=position(db, booking))


# --- moving people --------------------------------------------------------

def _give_place(db, booking):
    db.execute("UPDATE bookings SET status = 'going' WHERE id = ?", (booking["id"],))
    drop_unsent(db, booking["id"], "waiting", "free_place")


def settle(app, db, trip_id, free_before=None, quiet=None):
    """Hand out or offer any free places.

    `free_before` is the number free before the change: if more are free now,
    everyone waiting is told again. `quiet` is a booking id that the caller
    will email itself.
    """
    trip = get_trip(db, trip_id)
    if trip["cancelled"] or app.now() >= trip["starts_at"]:
        return
    free = free_places(db, trip)
    if free_before is not None and free > free_before:
        db.execute("UPDATE bookings SET offer_told = 0 WHERE trip_id = ?", (trip_id,))

    if not in_late_window(app, trip):
        for booking in waiting_list(db, trip_id):
            if size(booking) <= free:
                free -= size(booking)
                _give_place(db, booking)
                app.record(db, None, "promoted", booking["member_id"], trip_id)
                if booking["id"] != quiet:
                    send(app, db, "going", trip, get_booking(db, trip_id, booking["member_id"]))
    elif free > 0:
        for booking in waiting_list(db, trip_id):
            if not booking["offer_told"]:
                db.execute("UPDATE bookings SET offer_told = 1 WHERE id = ?", (booking["id"],))
                send(app, db, "free_place", trip, booking, free_places=free)


# --- what members and organisers do ---------------------------------------

def _guest_name(app, body):
    """None if the caller didn't mention a guest, '' for no guest."""
    if body.get("guest_name") is None:
        return None
    name = validate.text(body["guest_name"], "guest_name", required=False)
    if name and app.config.guest_limit < 1:
        raise Conflict("no_guests", "Guests can't be booked.")
    return name


def sign_up(app, db, trip, member_id, actor_id, body):
    """Sign a member up, or change the guest on their booking."""
    check_open(app, trip)
    guest = _guest_name(app, body)
    booking = get_booking(db, trip["id"], member_id)
    if booking:
        _change_guest(app, db, trip, booking, actor_id, guest)
    else:
        _new_booking(app, db, trip, member_id, actor_id, guest or None)
    booking = get_booking(db, trip["id"], member_id)
    if booking["status"] == "going":
        return {"status": "going"}
    return {"status": "waiting", "position": position(db, booking)}


def _new_booking(app, db, trip, member_id, actor_id, guest):
    free = free_places(db, trip)
    # Outside the late window everyone joins the queue and `settle` moves them
    # up if they fit. Inside it, they go straight in only if nobody is waiting.
    straight_in = (in_late_window(app, trip) and not waiting_list(db, trip["id"])
                   and free >= (2 if guest else 1))
    booking_id = db.execute(
        "INSERT INTO bookings (trip_id, member_id, status, guest_name) VALUES (?,?,?,?)",
        (trip["id"], member_id, "going" if straight_in else "waiting", guest)).lastrowid
    if not in_late_window(app, trip):
        settle(app, db, trip["id"], quiet=booking_id)
    booking = get_booking(db, trip["id"], member_id)
    action = "signed_up" if booking["status"] == "going" else "joined_waiting"
    app.record(db, actor_id, action, member_id, trip["id"])
    confirm(app, db, trip, booking, actor_id != member_id)
    settle(app, db, trip["id"])  # late window: tell a newcomer about a free place


def _change_guest(app, db, trip, booking, actor_id, guest):
    old = booking["guest_name"] or ""
    if guest is None or guest == old:
        return
    free = free_places(db, trip)
    if guest and not old:
        if booking["status"] == "waiting":
            raise Conflict("trip_full", "The trip is full, so a guest can't be added while you "
                                        "are waiting. Your booking hasn't changed.")
        offered = in_late_window(app, trip) and waiting_list(db, trip["id"])
        if free < 1 or offered:
            raise Conflict("trip_full", "There is no place free for a guest. "
                                        "Your booking hasn't changed.")
    db.execute("UPDATE bookings SET guest_name = ? WHERE id = ?", (guest or None, booking["id"]))
    drop_unsent(db, booking["id"], "going", "waiting")
    app.record(db, actor_id, "guest_changed", booking["member_id"], trip["id"])
    settle(app, db, trip["id"], free_before=free, quiet=booking["id"])
    confirm(app, db, trip, get_booking(db, trip["id"], booking["member_id"]),
            actor_id != booking["member_id"])


def drop_out(app, db, trip, member_id, actor_id):
    check_open(app, trip)
    booking = get_booking(db, trip["id"], member_id)
    if not booking:
        raise Conflict("not_signed_up", "There is no sign-up for this trip to drop.")
    send(app, db, "dropped", trip, booking, by_organiser=actor_id != member_id)
    remove(app, db, trip, booking, actor_id)


def remove(app, db, trip, booking, actor_id):
    """Take a booking off an open trip and pass on any place it held."""
    free = free_places(db, trip)
    drop_unsent(db, booking["id"], "reminder", "free_place", "going", "waiting")
    db.execute("DELETE FROM bookings WHERE id = ?", (booking["id"],))
    app.record(db, actor_id, "dropped_out", booking["member_id"], trip["id"])
    settle(app, db, trip["id"], free_before=free)
    if booking["status"] == "going" and in_late_window(app, trip):
        _tell_contacts(app, db, trip, booking["member_id"])


def _tell_contacts(app, db, trip, dropped_id):
    """A late drop-out: the organisers may want to phone people waiting."""
    dropped = db.execute("SELECT name FROM members WHERE id = ?", (dropped_id,)).fetchone()
    replies = reply_addresses(app, db, trip["id"])
    for address in replies:
        contact = db.execute("SELECT name FROM members WHERE email = ?", (address,)).fetchone()
        app.mailer.queue(
            db, "late_dropout", address,
            {"name": contact["name"] if contact else "there", "dropped_name": dropped["name"],
             "title": trip["title"], "starts_at": app.when(trip["starts_at"]),
             "waiting_count": len(waiting_list(db, trip["id"]))},
            reply_to=replies, about_member_id=dropped_id)


def accept(app, db, trip, member_id, actor_id):
    """Take a place offered in the late window."""
    check_open(app, trip)
    booking = get_booking(db, trip["id"], member_id)
    if not booking:
        raise Conflict("not_waiting", "You need to be on the waiting list to accept a place.")
    if booking["status"] == "going":
        return {"status": "going"}  # a second click does no harm
    if not in_late_window(app, trip):
        raise Conflict("no_offer", "There is no place to accept. Free places are given out "
                                   "in waiting list order.")
    free = free_places(db, trip)
    if free < 1:
        raise Conflict("place_taken", "That place has been taken. You are still on the waiting list.")
    without_guest = size(booking) > free
    if without_guest:
        db.execute("UPDATE bookings SET guest_name = NULL WHERE id = ?", (booking["id"],))
        app.record(db, actor_id, "guest_changed", member_id, trip["id"])
    _give_place(db, booking)
    app.record(db, actor_id, "accepted", member_id, trip["id"])
    extra = ({"guest_line": "Only one place was free, so your guest is not booked."}
             if without_guest else {})
    send(app, db, "going", trip, get_booking(db, trip["id"], member_id),
         by_organiser=actor_id != member_id, **extra)
    return {"status": "going"}


def send_due_reminders(app, db, trip):
    due = app.reminder_due(trip["starts_at"])
    if trip["cancelled"] or not due <= app.now() < trip["starts_at"]:
        return
    rows = db.execute("SELECT * FROM bookings WHERE trip_id = ? AND status = 'going'"
                      " AND reminded = 0 ORDER BY id", (trip["id"],)).fetchall()
    for booking in rows:
        send(app, db, "reminder", trip, booking)
        db.execute("UPDATE bookings SET reminded = 1 WHERE id = ?", (booking["id"],))
