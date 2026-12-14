"""Places and the waiting list: the rules for who gets on a trip."""
import json
from datetime import timedelta

from . import clock, mail
from .db import insert, log, update
from .errors import Refused


def party(booking):
    """How many places a booking needs: the member and any guests."""
    return 1 + len(json.loads(booking["guests"]))


def guest_names(booking):
    return ", ".join(json.loads(booking["guests"])) or None


def find(tx, trip_id, member_id):
    return tx.one("SELECT * FROM bookings WHERE trip_id = ? AND member_id = ?", trip_id, member_id)


def listing(tx, trip_id, state):
    return tx.all("SELECT b.*, m.name, m.phone FROM bookings b JOIN members m ON m.id = b.member_id "
                  "WHERE b.trip_id = ? AND b.state = ? ORDER BY b.seq", trip_id, state)


def places_taken(tx, trip_id):
    return sum(party(b) for b in listing(tx, trip_id, "going"))


def free_places(tx, trip):
    return max(0, trip["places"] - places_taken(tx, trip["id"]))


def started(tx, trip):
    return trip["starts_at"] <= tx.now_text


def in_late_window(tx, trip):
    window = timedelta(hours=tx.config.late_window_hours)
    return not started(tx, trip) and clock.parse(trip["starts_at"]) - tx.now <= window


def standing(tx, booking):
    """What we tell someone about where they are."""
    if booking["state"] == "going":
        return {"status": "going"}
    ahead = tx.one("SELECT COUNT(*) FROM bookings WHERE trip_id = ? AND state = 'waiting' "
                   "AND seq < ?", booking["trip_id"], booking["seq"])[0]
    return {"status": "waiting", "position": ahead + 1}


def require_open(tx, trip):
    if trip["cancelled"]:
        raise Refused("This trip has been cancelled.")
    if started(tx, trip):
        raise Refused("This trip has already started.")


def _email_booking(tx, trip, member_id, template, **values):
    booking = find(tx, trip["id"], member_id)
    if booking:
        state = booking["state"]
        values.setdefault("guest_name", guest_names(booking))
        values.setdefault("position", standing(tx, booking).get("position"))
        # A pair can be waiting while one place is free in the last hours: say so.
        free_now = (state == "waiting" and in_late_window(tx, trip) and free_places(tx, trip) > 0)
        values.setdefault("accept_alone", guest_names(booking) if free_now else None)
    else:
        state = "none"
    mail.about_trip(tx, template.removesuffix("_by_organiser"), trip, member_id,
                    template=template, booking=state, **values)


def sign_up(tx, trip, member_id, guests, actor_id):
    """Sign up, or change the guest of an existing booking. `guests` None means "leave as is"."""
    require_open(tx, trip)
    suffix = "" if actor_id == member_id else "_by_organiser"
    booking = find(tx, trip["id"], member_id)
    free = free_places(tx, trip)

    if booking is None:
        guests = guests or []
        state = "going" if 1 + len(guests) <= free else "waiting"
        insert(tx.conn, "bookings", trip_id=trip["id"], member_id=member_id, state=state,
               guests=json.dumps(guests))
        log(tx, actor_id, "signed_up" if state == "going" else "joined_waiting_list",
            trip["id"], member_id, guests=guests)
        _email_booking(tx, trip, member_id,
                       ("signed_up" if state == "going" else "waiting") + suffix)

    elif guests is not None and guests != json.loads(booking["guests"]):
        before = json.loads(booking["guests"])
        extra = len(guests) - len(before)
        if booking["state"] == "going" and extra > free:
            raise Refused("There is no free place for a guest. Your booking has not changed.")
        state = booking["state"]
        # Someone waiting who now fits, because they need fewer places, gets in at once.
        if state == "waiting" and party(booking) > free >= 1 + len(guests):
            state = "going"
        update_booking(tx, booking, state=state, guests=json.dumps(guests))
        log(tx, actor_id, "guest_changed", trip["id"], member_id, before=before, after=guests)
        promoted = state != booking["state"]
        if promoted:
            log(tx, None, "moved_from_waiting_list", trip["id"], member_id)
        _email_booking(tx, trip, member_id, ("promoted" if promoted else "guest_changed") + suffix)

    return standing(tx, find(tx, trip["id"], member_id))


def update_booking(tx, booking, **values):
    changes = ", ".join(f"{column} = ?" for column in values)
    tx.run(f"UPDATE bookings SET {changes} WHERE seq = ?", *values.values(), booking["seq"])


def drop_out(tx, trip, member_id, actor_id):
    require_open(tx, trip)
    booking = find(tx, trip["id"], member_id)
    if booking is None:
        raise Refused("Not signed up for this trip, so there is nothing to drop out of.")
    remove(tx, trip, booking, actor_id, "dropped_out")
    suffix = "" if actor_id == member_id else "_by_organiser"
    _email_booking(tx, trip, member_id, "dropped_out" + suffix, guest_name=guest_names(booking))


def remove(tx, trip, booking, actor_id, action):
    """Delete a booking. In the last hours the trip's contacts hear that a place was given up."""
    tx.run("DELETE FROM bookings WHERE seq = ?", booking["seq"])
    log(tx, actor_id, action, trip["id"], booking["member_id"], was=booking["state"],
        guests=json.loads(booking["guests"]))
    if booking["state"] == "going" and in_late_window(tx, trip):
        contacts = tx.all("SELECT member_id FROM contacts WHERE trip_id = ?", trip["id"])
        for contact in contacts:
            mail.about_trip(tx, "late_dropout", trip, contact["member_id"])
        if not contacts:
            mail.about_trip(tx, "late_dropout", trip, None)


def accept(tx, trip, member_id, actor_id):
    """Take a freed place in the last hours before a trip. First to ask gets it."""
    require_open(tx, trip)
    booking = find(tx, trip["id"], member_id)
    if booking is None:
        raise Refused("Only people on the waiting list can accept a place.")
    if booking["state"] == "going":
        return {"status": "going"}
    if not in_late_window(tx, trip):
        raise Refused("Places are still being given out in order; there is nothing to accept.")
    free = free_places(tx, trip)
    if free < 1:
        raise Refused("Sorry, the place has already been taken. You are still on the waiting list.")
    guests = json.loads(booking["guests"])
    left_out = None
    if 1 + len(guests) > free:
        left_out, guests = guest_names(booking), []
    update_booking(tx, booking, state="going", guests=json.dumps(guests))
    log(tx, actor_id, "accepted_place", trip["id"], member_id, guests=guests, left_out=left_out)
    suffix = "" if actor_id == member_id else "_by_organiser"
    _email_booking(tx, trip, member_id, "signed_up" + suffix, left_out=left_out)
    return {"status": "going"}


def settle(tx):
    """Bring every coming trip up to date. Safe to call at any time, any number of times.

    Run after every change and twice a second: it moves people off waiting lists, tells them about
    late free places and writes reminders that have become due.
    """
    for trip in tx.all("SELECT * FROM trips WHERE NOT cancelled AND starts_at > ?", tx.now_text):
        if in_late_window(tx, trip):
            _offer_free_places(tx, trip)
        else:
            _fill_from_waiting_list(tx, trip)
        _write_reminders(tx, trip)


def _fill_from_waiting_list(tx, trip):
    """First come, first served; someone whose party doesn't fit is passed over, not moved."""
    while True:
        free = free_places(tx, trip)
        fits = next((b for b in listing(tx, trip["id"], "waiting") if party(b) <= free), None)
        if fits is None:
            break
        update_booking(tx, fits, state="going")
        log(tx, None, "moved_from_waiting_list", trip["id"], fits["member_id"])
        _email_booking(tx, trip, fits["member_id"], "promoted")
    if trip["offered"]:
        update(tx.conn, "trips", trip["id"], offered=0)


def _offer_free_places(tx, trip):
    free = free_places(tx, trip)
    if free > trip["offered"]:
        for booking in listing(tx, trip["id"], "waiting"):
            _email_booking(tx, trip, booking["member_id"], "free_place", accept_alone=None)
    if free != trip["offered"]:
        update(tx.conn, "trips", trip["id"], offered=free)


def _write_reminders(tx, trip):
    config = tx.config
    due = clock.reminder_due(trip["starts_at"], config.zone, config.reminder_days,
                             config.reminder_hour)
    if tx.now < due:
        return
    unsent = tx.all(
        "SELECT member_id FROM bookings b WHERE trip_id = ? AND state = 'going' AND NOT EXISTS "
        "(SELECT 1 FROM reminders r WHERE r.trip_id = b.trip_id AND r.member_id = b.member_id "
        "AND r.time_version = ?) ORDER BY seq", trip["id"], trip["time_version"])
    for row in unsent:
        insert(tx.conn, "reminders", trip_id=trip["id"], member_id=row["member_id"],
               time_version=trip["time_version"])
        _email_booking(tx, trip, row["member_id"], "reminder")
