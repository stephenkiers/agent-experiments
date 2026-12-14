"""Who gets a place. All the rules about places are in this file.

- First come, first served. A member and their guest need two places and wait together.
- A freed place goes to the first person waiting who fits; someone who doesn't fit is
  passed over but keeps their spot in the queue.
- If one place is free and only member-plus-guest bookings are waiting, it is offered to
  them one at a time, to take without the guest, for claim_hours each.
- In the last late_window_hours nothing is handed out: those who could use a free place
  are told, and the first to accept gets it.
"""

from . import mail, validate
from .clock import iso, reminder_time
from .errors import Refused


def size(booking):
    return 2 if booking["guest_name"] else 1


def get_trip(tx, trip_id):
    trip = tx.one("SELECT * FROM trips WHERE id = ?", trip_id)
    if trip is None:
        raise Refused(404, "We can't find that trip.")
    return trip


def has_started(tx, trip):
    return tx.now >= trip["starts_at"]


def late_from(tx, trip):
    return trip["starts_at"] - tx.settings.late_window_hours * 3600


def is_late(tx, trip):
    return tx.now >= late_from(tx, trip)


def on_trip(tx, trip_id):
    return tx.all("SELECT * FROM bookings WHERE trip_id = ? ORDER BY id", trip_id)


def booking_of(tx, trip_id, member_id):
    return tx.one("SELECT * FROM bookings WHERE trip_id = ? AND member_id = ?", trip_id, member_id)


def waiting(rows):
    return [row for row in rows if row["status"] == "waiting"]


def places_taken(rows):
    return sum(size(row) for row in rows if row["status"] == "going")


def free_places(trip, rows):
    return trip["places"] - places_taken(rows)  # negative if places were cut


def position(rows, booking):
    return [row["id"] for row in waiting(rows)].index(booking["id"]) + 1


def can_accept(tx, trip, rows, booking):
    if trip["cancelled"] or has_started(tx, trip) or booking["status"] != "waiting":
        return False
    free = free_places(trip, rows)
    if free < 1:
        return False
    if not is_late(tx, trip):
        return booking["offer_expires_at"] is not None and booking["offer_expires_at"] > tx.now
    if size(booking) <= free:
        return True
    # A pair may take a single place alone if nobody waiting needs just one,
    # or if we have already told them they can.
    return bool(booking["late_notified"]) or all(size(row) == 2 for row in waiting(rows))


def status_of(tx, trip_id, member_id):
    """{"status": "going"}, {"status": "waiting", "position": n} or {"status": "none"}."""
    booking = booking_of(tx, trip_id, member_id)
    if booking is None:
        return {"status": "none"}
    if booking["status"] == "going":
        return {"status": "going"}
    return {"status": "waiting", "position": position(on_trip(tx, trip_id), booking)}


def notify(tx, kind, trip, booking, **values):
    member = tx.one("SELECT * FROM members WHERE id = ?", booking["member_id"])
    if member["active"]:
        values.setdefault("guest_name", booking["guest_name"])
        mail.queue(tx, kind, to=member["email"], member_id=member["id"], name=member["name"],
                   trip=trip, **values)


def settle(tx, trip_id):
    """Bring a trip up to date after any change, or because time has passed.

    Safe to call at any time: with nothing to do it does nothing.
    """
    trip = get_trip(tx, trip_id)
    if trip["cancelled"] or has_started(tx, trip):
        return
    if is_late(tx, trip):
        _announce_free_places(tx, trip)
    else:
        _fill_places(tx, trip)
    _send_due_reminders(tx, trip)


def _give_place(tx, booking):
    tx.run("UPDATE bookings SET status = 'going', offer_expires_at = NULL, offer_passed = 0,"
           " late_notified = 0 WHERE id = ?", booking["id"])


def _fill_places(tx, trip):
    tx.run("UPDATE bookings SET late_notified = 0 WHERE trip_id = ?", trip["id"])
    tx.run("UPDATE bookings SET offer_expires_at = NULL, offer_passed = 1"
           " WHERE trip_id = ? AND offer_expires_at <= ?", trip["id"], tx.now)
    rows = on_trip(tx, trip["id"])
    free = free_places(trip, rows)
    offer_held = any(row["offer_expires_at"] for row in rows)

    if free >= 2 or (free == 1 and not offer_held):
        for row in waiting(rows):
            if size(row) <= free:
                free -= size(row)
                _give_place(tx, row)
                notify(tx, "promoted", trip, row)

    rows = on_trip(tx, trip["id"])
    if free <= 0:
        # Nothing to offer. The next place to come free starts again from the top.
        tx.run("UPDATE bookings SET offer_expires_at = NULL, offer_passed = 0 WHERE trip_id = ?",
               trip["id"])
    elif free == 1 and not any(row["offer_expires_at"] for row in rows):
        # Anyone still waiting here has a guest, or they would have had the place.
        candidate = next((row for row in waiting(rows) if not row["offer_passed"]), None)
        if candidate is not None:
            deadline = min(tx.now + tx.settings.claim_hours * 3600, late_from(tx, trip))
            tx.run("UPDATE bookings SET offer_expires_at = ? WHERE id = ?", deadline, candidate["id"])
            notify(tx, "offer", trip, candidate, expires_at=deadline,
                   deadline=mail.readable(deadline, tx.settings.zone))


def _announce_free_places(tx, trip):
    tx.run("UPDATE bookings SET offer_expires_at = NULL, offer_passed = 0 WHERE trip_id = ?",
           trip["id"])
    rows = on_trip(tx, trip["id"])
    if free_places(trip, rows) <= 0:
        tx.run("UPDATE bookings SET late_notified = 0 WHERE trip_id = ?", trip["id"])
        return
    for row in waiting(rows):
        if not row["late_notified"] and can_accept(tx, trip, rows, row):
            tx.run("UPDATE bookings SET late_notified = 1 WHERE id = ?", row["id"])
            notify(tx, "place_free", trip, row)


def _send_due_reminders(tx, trip):
    settings = tx.settings
    due = reminder_time(trip["starts_at"], settings.reminder_days, settings.reminder_hour,
                        settings.zone)
    if tx.now < due:
        return
    unreminded = tx.all(
        "SELECT * FROM bookings b WHERE trip_id = ? AND status = 'going' AND NOT EXISTS"
        " (SELECT 1 FROM reminders r WHERE r.trip_id = b.trip_id AND r.member_id = b.member_id)",
        trip["id"])
    for row in unreminded:
        tx.run("INSERT INTO reminders (trip_id, member_id) VALUES (?, ?)", trip["id"], row["member_id"])
        notify(tx, "reminder", trip, row)


def _open_trip(tx, trip_id):
    """The up-to-date trip, refusing if bookings can no longer change."""
    settle(tx, trip_id)
    trip = get_trip(tx, trip_id)
    if trip["cancelled"]:
        raise Refused(409, "This trip has been cancelled.")
    if has_started(tx, trip):
        raise Refused(409, "This trip has already started, so bookings can't be changed.")
    return trip


def _require_booking(tx, trip_id, member_id):
    booking = booking_of(tx, trip_id, member_id)
    if booking is None:
        raise Refused(409, "There is no booking on this trip to change.")
    return booking


def sign_up(tx, trip_id, member_id, actor_id, guest_name=None):
    trip = _open_trip(tx, trip_id)
    guest = validate.line(guest_name, "guest's name", limit=100, required=False) or None
    existing = booking_of(tx, trip_id, member_id)
    if existing is not None:
        if guest and not existing["guest_name"]:
            _add_guest(tx, trip, existing, guest, actor_id)
        return status_of(tx, trip_id, member_id)  # otherwise signing up again changes nothing

    tx.run("INSERT INTO bookings (trip_id, member_id, status, guest_name) VALUES (?, ?, 'waiting', ?)",
           trip_id, member_id, guest)
    booking = booking_of(tx, trip_id, member_id)
    rows = on_trip(tx, trip_id)
    # settle() has just run, so nobody already waiting is owed a place that is free now.
    if is_late(tx, trip):
        held_for_others = len(waiting(rows)) > 1
    else:
        held_for_others = free_places(trip, rows) == 1 and any(r["offer_expires_at"] for r in rows)
    if size(booking) <= free_places(trip, rows) and not held_for_others:
        _give_place(tx, booking)
        notify(tx, "signed_up", trip, booking)
    else:
        notify(tx, "waitlisted", trip, booking, position=position(rows, booking))
    tx.record(actor_id, "signup", member_id=member_id, trip_id=trip_id)
    settle(tx, trip_id)
    return status_of(tx, trip_id, member_id)


def _add_guest(tx, trip, booking, guest, actor_id):
    rows = on_trip(tx, trip["id"])
    free = free_places(trip, rows)
    if booking["status"] == "going":
        if is_late(tx, trip):
            taken_by_others = bool(waiting(rows))
        else:
            taken_by_others = any(row["offer_expires_at"] for row in rows)
        room = free >= 1 and not taken_by_others
    else:
        room = free >= 2
    if not room:
        raise Refused(409, "There isn't room for a guest on this trip. The booking is unchanged.")
    tx.run("UPDATE bookings SET guest_name = ? WHERE id = ?", guest, booking["id"])
    notify(tx, "guest_changed", trip, booking, guest_name=guest)
    tx.record(actor_id, "guest_add", member_id=booking["member_id"], trip_id=trip["id"])
    settle(tx, trip["id"])


def _warn_contacts(tx, trip, booking):
    """Tell the trip's organisers that a place was given up at short notice."""
    member = tx.one("SELECT * FROM members WHERE id = ?", booking["member_id"])
    recipients = [(row["email"], row["id"]) for row in mail.contacts_of(tx, trip["id"])]
    if not recipients and tx.settings.club_contact:
        recipients = [(tx.settings.club_contact, None)]
    for address, organiser_id in recipients:
        mail.queue(tx, "late_dropout", to=address, member_id=organiser_id, name=member["name"],
                   trip=trip, guest_name=booking["guest_name"])


def release(tx, trip, booking):
    """Take someone off an open trip and pass on whatever they held."""
    tx.run("DELETE FROM bookings WHERE id = ?", booking["id"])
    if booking["status"] == "going" and is_late(tx, trip):
        _warn_contacts(tx, trip, booking)


def drop_out(tx, trip_id, member_id, actor_id):
    trip = _open_trip(tx, trip_id)
    booking = _require_booking(tx, trip_id, member_id)
    notify(tx, "dropped_out", trip, booking)
    release(tx, trip, booking)
    tx.record(actor_id, "dropout", member_id=member_id, trip_id=trip_id)
    settle(tx, trip_id)
    return {"status": "none"}


def remove_guest(tx, trip_id, member_id, actor_id):
    trip = _open_trip(tx, trip_id)
    booking = _require_booking(tx, trip_id, member_id)
    if not booking["guest_name"]:
        raise Refused(409, "There is no guest on this booking.")
    tx.run("UPDATE bookings SET guest_name = NULL, offer_expires_at = NULL WHERE id = ?", booking["id"])
    notify(tx, "guest_changed", trip, booking, guest_name=None)
    if booking["status"] == "going" and is_late(tx, trip):
        _warn_contacts(tx, trip, booking)
    tx.record(actor_id, "guest_remove", member_id=member_id, trip_id=trip_id)
    settle(tx, trip_id)
    return status_of(tx, trip_id, member_id)


def accept(tx, trip_id, member_id, actor_id):
    trip = _open_trip(tx, trip_id)
    booking = _require_booking(tx, trip_id, member_id)
    if booking["status"] == "going":
        return {"status": "going"}  # a second click
    rows = on_trip(tx, trip_id)
    if not can_accept(tx, trip, rows, booking):
        raise Refused(409, "Sorry, there is no place available for you to accept at the moment.")
    if size(booking) > free_places(trip, rows):
        tx.run("UPDATE bookings SET guest_name = NULL WHERE id = ?", booking["id"])
    _give_place(tx, booking)
    notify(tx, "promoted", trip, booking_of(tx, trip_id, member_id))
    tx.record(actor_id, "accept", member_id=member_id, trip_id=trip_id)
    settle(tx, trip_id)
    return {"status": "going"}


def my_view(tx, trip, rows, member_id):
    """The `me` part of a trip."""
    me = {"status": "none", "position": None, "guest_name": None,
          "offer_expires_at": None, "can_accept": False}
    booking = next((row for row in rows if row["member_id"] == member_id), None)
    if booking is None:
        return me
    offered = (booking["offer_expires_at"] or 0) > tx.now and not has_started(tx, trip)
    me.update(
        status="offered" if offered else booking["status"],
        guest_name=booking["guest_name"],
        offer_expires_at=iso(booking["offer_expires_at"]) if offered else None,
        can_accept=can_accept(tx, trip, rows, booking),
    )
    if me["status"] == "waiting":
        me["position"] = position(rows, booking)
    return me
