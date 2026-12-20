"""Who gets a place: signing up, dropping out, the waiting list and reminders.

allocate() is the single place where waiting people are moved up or offered a
place. Call it after anything that might change who can go; the server also
calls it every half second so that time-based rules happen by themselves.
"""
from datetime import datetime, time, timedelta

from . import mail
from .common import Refused, format_time, local_text, parse_time

GOING, WAITING = "going", "waiting"


def size(booking):
    return 2 if booking["guest_name"] else 1


def has_started(work, trip):
    return parse_time(trip["starts_at"]) <= work.now


def is_late(work, trip):
    """Inside the last hours, places go to whoever accepts first."""
    window = timedelta(hours=work.config.late_window_hours)
    return work.now >= parse_time(trip["starts_at"]) - window


def check_signups_open(work, trip):
    """Refuse a new person on a trip once sign-ups have closed before the start."""
    closes = work.config.signup_closes_hours
    # Compared in seconds, so that a very large setting can't overflow a date.
    left = (parse_time(trip["starts_at"]) - work.now).total_seconds()
    if closes and left < closes * 3600:
        raise Refused(409, "Sign-ups for this trip have closed.")


def check_room_to_wait(work, trip):
    """Refuse a new booking that would have to wait when the waiting list is full."""
    limit = trip["reserve_limit"]
    if limit is None or len(bookings(work, trip["id"], WAITING)) < limit:
        return
    if limit == 0:
        raise Refused(409, "There isn't room on this trip, and it has no waiting list.")
    raise Refused(409, "There isn't room on this trip, and its waiting list is full.")


def has_offer(work, booking):
    expires = booking["offer_expires_at"]
    return expires is not None and parse_time(expires) > work.now


def get_trip(work, trip_id):
    trip = work.conn.execute("SELECT * FROM trips WHERE id = ?", (trip_id,)).fetchone()
    if trip is None:
        raise Refused(404, "That trip could not be found.")
    return trip


def bookings(work, trip_id, status):
    return work.conn.execute(
        "SELECT * FROM bookings WHERE trip_id = ? AND status = ? ORDER BY id",
        (trip_id, status)).fetchall()


def find_booking(work, trip_id, member_id):
    return work.conn.execute("SELECT * FROM bookings WHERE trip_id = ? AND member_id = ?",
                             (trip_id, member_id)).fetchone()


def places_taken(work, trip_id):
    return sum(size(b) for b in bookings(work, trip_id, GOING))


def position(work, booking):
    return work.conn.execute(
        "SELECT COUNT(*) FROM bookings WHERE trip_id = ? AND status = ? AND id <= ?",
        (booking["trip_id"], WAITING, booking["id"])).fetchone()[0]


def standing(work, booking):
    """The reply that tells someone where they stand."""
    if booking["status"] == GOING:
        return {"status": GOING}
    return {"status": WAITING, "position": position(work, booking)}


def email(work, kind, member_id, trip, **values):
    member = work.conn.execute("SELECT * FROM members WHERE id = ? AND active",
                               (member_id,)).fetchone()
    if member is None:
        return
    booking = find_booking(work, trip["id"], member_id)
    values.setdefault("guest_name", (booking and booking["guest_name"]) or "")
    mail.queue(work, kind, member, trip, **values)


# --- allocation ---------------------------------------------------------------

def allocate(work, trip_id):
    """Bring one trip's waiting list, offers and reminders up to date."""
    trip = get_trip(work, trip_id)
    if trip["cancelled"] or has_started(work, trip):
        clear_offers(work, trip_id)
        return
    if is_late(work, trip):
        _offer_to_all(work, trip)
    else:
        _move_up(work, trip)
    _send_due_reminders(work, trip)


def clear_offers(work, trip_id):
    work.conn.execute("UPDATE bookings SET offer_expires_at = NULL WHERE trip_id = ?",
                      (trip_id,))


def _free_places(work, trip):
    free = trip["places"] - places_taken(work, trip["id"])
    if free <= 0:
        # Nothing to offer, and everyone gets a fresh turn next time.
        work.conn.execute("UPDATE bookings SET offer_expires_at = NULL, offer_passed = 0 "
                          "WHERE trip_id = ?", (trip["id"],))
    return free


def _move_up(work, trip):
    """The normal rules: first come, first served, automatically.

    When only one place is free and everyone waiting has a guest, it is offered
    to them one at a time to take without the guest.
    """
    work.conn.execute(
        "UPDATE bookings SET offer_expires_at = NULL, offer_passed = 1 "
        "WHERE trip_id = ? AND offer_expires_at <= ?", (trip["id"], format_time(work.now)))
    while True:
        free = _free_places(work, trip)
        waiting = bookings(work, trip["id"], WAITING)
        if free <= 0 or not waiting:
            return
        # A lone place on offer to a pair is held for them.
        if free == 1 and any(b["offer_expires_at"] and size(b) > 1 for b in waiting):
            return
        fits = next((b for b in waiting if size(b) <= free), None)
        if fits is None:
            break
        work.conn.execute(
            "UPDATE bookings SET status = ?, offer_expires_at = NULL, offer_passed = 0 "
            "WHERE id = ?", (GOING, fits["id"]))
        email(work, "promoted", fits["member_id"], trip)
    following = next((b for b in waiting if not b["offer_passed"]), None)
    if following is not None:
        window_opens = parse_time(trip["starts_at"]) - timedelta(
            hours=work.config.late_window_hours)
        deadline = min(work.now + timedelta(hours=work.config.claim_hours), window_opens)
        _make_offer(work, trip, following, "offer", deadline)


def _offer_to_all(work, trip):
    """The late rules: tell everyone who can use a free place; first to accept."""
    free = _free_places(work, trip)
    if free <= 0:
        return
    waiting = bookings(work, trip["id"], WAITING)
    eligible = [b for b in waiting if size(b) <= free] or waiting
    starts = parse_time(trip["starts_at"])
    for booking in waiting:
        # Anyone already holding an offer keeps it, now on the late terms.
        if booking["offer_expires_at"] == trip["starts_at"]:
            continue
        if booking["offer_expires_at"] or booking in eligible:
            _make_offer(work, trip, booking, "place_free", starts)


def _make_offer(work, trip, booking, kind, deadline):
    work.conn.execute("UPDATE bookings SET offer_expires_at = ? WHERE id = ?",
                      (format_time(deadline), booking["id"]))
    email(work, kind, booking["member_id"], trip,
          deadline=local_text(deadline, work.config.zone))


# --- reminders ----------------------------------------------------------------

def reminder_time(work, trip):
    """reminder_hour, club time, reminder_days before the day of the trip."""
    zone = work.config.zone
    day = parse_time(trip["starts_at"]).astimezone(zone).date()
    day -= timedelta(days=work.config.reminder_days)
    return datetime.combine(day, time(work.config.reminder_hour), tzinfo=zone)


def _send_due_reminders(work, trip):
    if work.now < reminder_time(work, trip):
        return
    due = work.conn.execute(
        "SELECT member_id FROM bookings WHERE trip_id = ? AND status = ? AND member_id NOT IN "
        "(SELECT member_id FROM reminded WHERE trip_id = ?) ORDER BY id",
        (trip["id"], GOING, trip["id"])).fetchall()
    for row in due:
        work.conn.execute("INSERT INTO reminded VALUES (?, ?)", (trip["id"], row["member_id"]))
        email(work, "reminder", row["member_id"], trip)


# --- what members (and organisers on their behalf) do -------------------------

def open_trip(work, trip_id):
    """The trip, brought up to date, if bookings can still be changed."""
    trip = get_trip(work, trip_id)
    if trip["cancelled"]:
        raise Refused(409, "This trip has been cancelled.")
    if has_started(work, trip):
        raise Refused(409, "This trip has already started, so bookings can't be changed.")
    allocate(work, trip_id)
    return trip


def sign_up(work, trip_id, member_id, guest_name=None):
    trip = open_trip(work, trip_id)
    booking = find_booking(work, trip_id, member_id)
    if booking is not None:
        if guest_name and guest_name != booking["guest_name"]:
            _add_guest(work, trip, booking, guest_name)
        return standing(work, find_booking(work, trip_id, member_id))

    check_signups_open(work, trip)
    wanted = 2 if guest_name else 1
    free = trip["places"] - places_taken(work, trip_id)
    # With nobody waiting a free place is theirs; otherwise join the queue and
    # let allocate() decide.
    status = GOING if wanted <= free and not bookings(work, trip_id, WAITING) else WAITING
    # Someone who can have a place straight away never really waits, so the
    # waiting list limit doesn't apply to them.
    fits_now = (wanted <= free and not is_late(work, trip)
                and not any(has_offer(work, b) for b in bookings(work, trip_id, WAITING)))
    if status == WAITING and not fits_now:
        check_room_to_wait(work, trip)
    work.conn.execute(
        "INSERT INTO bookings (trip_id, member_id, status, guest_name) VALUES (?,?,?,?)",
        (trip_id, member_id, status, guest_name))
    work.record("signup", member_id, trip_id)
    booking = find_booking(work, trip_id, member_id)
    if status == GOING:
        email(work, "signed_up", member_id, trip)
        allocate(work, trip_id)
    else:
        # Someone who can have a place straight away only hears that they have it.
        if not fits_now:
            email(work, "waitlisted", member_id, trip, position=position(work, booking))
        allocate(work, trip_id)
    return standing(work, find_booking(work, trip_id, member_id))


def _add_guest(work, trip, booking, guest_name):
    if booking["guest_name"]:
        raise Refused(409, "You can only bring one guest. To bring someone else, "
                           "remove your current guest first.")
    check_signups_open(work, trip)
    free = trip["places"] - places_taken(work, trip["id"])
    offered = any(has_offer(work, b) for b in bookings(work, trip["id"], WAITING))
    if booking["status"] != GOING or free < 1 or offered:
        raise Refused(409, "There isn't room to add a guest to this trip. "
                           "Your booking is unchanged.")
    work.conn.execute("UPDATE bookings SET guest_name = ? WHERE id = ?",
                      (guest_name, booking["id"]))
    work.record("guest_add", booking["member_id"], trip["id"])
    email(work, "guest_changed", booking["member_id"], trip)


def _require_booking(work, trip_id, member_id):
    booking = find_booking(work, trip_id, member_id)
    if booking is None:
        raise Refused(409, "There is no booking on this trip to change.")
    return booking


def _tell_contacts_if_late(work, trip, booking):
    if booking["status"] != GOING or not is_late(work, trip):
        return
    for row in work.conn.execute("SELECT member_id FROM contacts WHERE trip_id = ?",
                                 (trip["id"],)).fetchall():
        email(work, "late_dropout", row["member_id"], trip, guest_name="")


def release(work, trip, booking):
    """Take a booking off a trip and pass on what it frees."""
    work.conn.execute("DELETE FROM bookings WHERE id = ?", (booking["id"],))
    _tell_contacts_if_late(work, trip, booking)
    allocate(work, trip["id"])


def drop_out(work, trip_id, member_id):
    trip = open_trip(work, trip_id)
    booking = _require_booking(work, trip_id, member_id)
    work.record("dropout", member_id, trip_id)
    email(work, "dropped_out", member_id, trip)
    release(work, trip, booking)
    return {"status": "none"}


def remove_guest(work, trip_id, member_id):
    trip = open_trip(work, trip_id)
    booking = _require_booking(work, trip_id, member_id)
    if not booking["guest_name"]:
        raise Refused(409, "There is no guest on this booking.")
    work.conn.execute("UPDATE bookings SET guest_name = NULL WHERE id = ?", (booking["id"],))
    work.record("guest_remove", member_id, trip_id)
    email(work, "guest_changed", member_id, trip)
    _tell_contacts_if_late(work, trip, booking)
    allocate(work, trip_id)
    return standing(work, find_booking(work, trip_id, member_id))


def accept(work, trip_id, member_id):
    trip = open_trip(work, trip_id)
    booking = _require_booking(work, trip_id, member_id)
    if booking["status"] == GOING:
        return {"status": GOING}
    if not has_offer(work, booking):
        raise Refused(409, "There is no place on offer to you at the moment.")
    # An offer exists only while a place is free. A pair that doesn't fit
    # takes it without the guest.
    fits = size(booking) <= trip["places"] - places_taken(work, trip_id)
    work.conn.execute(
        "UPDATE bookings SET status = ?, guest_name = ?, offer_expires_at = NULL, "
        "offer_passed = 0 WHERE id = ?",
        (GOING, booking["guest_name"] if fits else None, booking["id"]))
    work.record("accept", member_id, trip_id)
    email(work, "signed_up", member_id, trip)
    allocate(work, trip_id)
    return {"status": GOING}
