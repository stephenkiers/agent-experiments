"""The rules for places: signing up, dropping out, the waiting list, and reminders.

In short:
* A guest takes a place, and a member and guest are always together.
* Freed places go to the waiting list in order; someone who doesn't fit is passed over but keeps
  their spot.
* In the last `late_window_hours` nothing is handed out automatically: everyone waiting is told,
  and the first to accept gets it.
* Organisers can raise or lower `places`, but nothing ever takes a place away from someone.

After any change that could free a place, call settle().
"""
from datetime import datetime, time, timedelta

from . import audit, clock, mailer, notices
from .errors import clash


def get(tx, trip_id, member_id):
    return tx.one("SELECT * FROM bookings WHERE trip_id = ? AND member_id = ?", trip_id, member_id)


def listed(tx, trip_id, status):
    """The people going, or waiting, in the order they joined."""
    return tx.all(
        "SELECT b.*, m.name, m.phone, m.email, m.id AS id FROM bookings b "
        "JOIN members m ON m.id = b.member_id WHERE b.trip_id = ? AND b.status = ? "
        "ORDER BY b.queue_number", trip_id, status)


def size(guest_name):
    return 2 if guest_name else 1


def places_taken(tx, trip_id):
    return tx.one("SELECT COALESCE(SUM(1 + (guest_name IS NOT NULL)), 0) FROM bookings "
                  "WHERE trip_id = ? AND status = 'going'", trip_id)[0]


def free_places(tx, trip):
    """Negative when an organiser has reduced the places below the number going."""
    return trip["places"] - places_taken(tx, trip["id"])


def has_started(tx, trip):
    return trip["starts_at"] <= tx.now


def is_open(tx, trip):
    return not trip["cancelled"] and not has_started(tx, trip)


def is_late(tx, trip):
    window = timedelta(hours=tx.settings.late_window_hours)
    return is_open(tx, trip) and clock.parse(trip["starts_at"]) - tx.moment <= window


def require_open(tx, trip):
    if trip["cancelled"]:
        raise clash("trip_cancelled", "This trip has been cancelled.")
    if has_started(tx, trip):
        raise clash("trip_started", "This trip has already started.")


def position(tx, booking):
    return tx.one("SELECT COUNT(*) FROM bookings WHERE trip_id = ? AND status = 'waiting' "
                  "AND queue_number <= ?", booking["trip_id"], booking["queue_number"])[0]


def state(tx, trip_id, member_id):
    """The reply to sign-up, accept and drop-out."""
    booking = get(tx, trip_id, member_id)
    if booking is None:
        return {"status": "not_signed_up"}
    if booking["status"] == "going":
        return {"status": "going"}
    return {"status": "waiting", "waiting": True, "position": position(tx, booking)}


def _confirm(tx, trip, member):
    """Email the member where they now stand."""
    booking = get(tx, trip["id"], member["id"])
    if booking["status"] == "going":
        notices.send(tx, member, "signup", trip, guest_name=booking["guest_name"])
    else:
        notices.send(tx, member, "waiting", trip, guest_name=booking["guest_name"],
                     position=position(tx, booking))


def sign_up(tx, trip, member, actor, guest_name=None):
    """Sign `member` up, or add or rename their guest. `actor` differs when an organiser does it."""
    require_open(tx, trip)
    free = free_places(tx, trip)
    # Late on, a free place belongs to the people already waiting until one of them accepts.
    held_for_waiting = is_late(tx, trip) and bool(listed(tx, trip["id"], "waiting"))
    booking = get(tx, trip["id"], member["id"])

    if booking is None:
        fits = free >= size(guest_name) and not held_for_waiting
        status = "going" if fits else "waiting"
        number = tx.one("SELECT COALESCE(MAX(queue_number), 0) + 1 FROM bookings")[0]
        tx.run("INSERT INTO bookings (trip_id, member_id, status, queue_number, guest_name) "
               "VALUES (?, ?, ?, ?, ?)", trip["id"], member["id"], status, number, guest_name)
        action = "signed_up" if fits else "joined_waiting"
    elif guest_name and guest_name != booking["guest_name"]:
        if not booking["guest_name"]:
            if booking["status"] == "going" and (free < 1 or held_for_waiting):
                raise clash("no_free_place", "There is no free place for a guest. "
                                             "Your own place has not changed.")
            if booking["status"] == "waiting" and free < 2:
                raise clash("no_free_place", "There is no room for you and a guest. "
                                             "Your place in the queue has not changed.")
        tx.run("UPDATE bookings SET guest_name = ? WHERE trip_id = ? AND member_id = ?",
               guest_name, trip["id"], member["id"])
        action = "guest_changed"
    else:
        # Nothing new. But an organiser may give a free place to someone who is waiting.
        if (actor["id"] != member["id"] and booking["status"] == "waiting"
                and free >= size(booking["guest_name"])):
            _take_place(tx, trip, member, actor, free)
        return

    audit.record(tx, action, by=actor, member=member, trip_id=trip["id"])
    _confirm(tx, trip, member)
    settle(tx, trip["id"], free_before=free)


def accept(tx, trip, member, actor):
    """A waiting member takes a free place."""
    require_open(tx, trip)
    booking = get(tx, trip["id"], member["id"])
    if booking is None:
        raise clash("not_waiting", "You are not on the waiting list for this trip.")
    if booking["status"] == "going":
        return  # clicked twice
    free = free_places(tx, trip)
    if free < size(booking["guest_name"]):
        if free > 0:
            raise clash("no_free_place", "Only one place is free. To take it, remove your "
                                         "guest first. Your place in the queue has not changed.")
        raise clash("no_free_place", "Sorry, there is no free place. "
                                     "You are still on the waiting list.")
    _take_place(tx, trip, member, actor, free)


def _take_place(tx, trip, member, actor, free_before):
    _move_up(tx, trip, member["id"])
    audit.record(tx, "accepted", by=actor, member=member, trip_id=trip["id"])
    booking = get(tx, trip["id"], member["id"])
    notices.send(tx, member, "promoted", trip, guest_name=booking["guest_name"])
    settle(tx, trip["id"], free_before=free_before)


def _move_up(tx, trip, member_id):
    tx.run("UPDATE bookings SET status = 'going', offered = 0 "
           "WHERE trip_id = ? AND member_id = ?", trip["id"], member_id)
    mailer.withdraw(tx, "kind = 'place_free' AND trip_id = ? AND member_id = ?",
                    trip["id"], member_id)


def drop_out(tx, trip, member, actor, guest_only=False):
    require_open(tx, trip)
    booking = get(tx, trip["id"], member["id"])
    if booking is None or (guest_only and not booking["guest_name"]):
        return  # already so; an error would only make them phone
    free = free_places(tx, trip)
    dropped = []
    if guest_only:
        tx.run("UPDATE bookings SET guest_name = NULL WHERE trip_id = ? AND member_id = ?",
               trip["id"], member["id"])
        audit.record(tx, "guest_changed", by=actor, member=member, trip_id=trip["id"])
        _confirm(tx, trip, member)
    else:
        remove(tx, trip, member)
        audit.record(tx, "dropped_out", by=actor, member=member, trip_id=trip["id"])
        notices.send(tx, member, "dropout", trip)
        if booking["status"] == "going":
            dropped.append(member["name"])
    settle(tx, trip["id"], free_before=free, dropped=dropped)


def remove(tx, trip, member):
    """Delete a booking, with any mail about it that has not gone yet."""
    key = (trip["id"], member["id"])
    unsent = tx.one("SELECT 1 FROM mail WHERE kind = 'reminder' AND trip_id = ? "
                    "AND member_id = ? AND retrying = 1", *key)
    mailer.withdraw(tx, "kind IN ('reminder', 'place_free') AND trip_id = ? AND member_id = ?",
                    *key)
    if unsent:  # they never had it, so they are due one if they sign up again
        forget_reminder(tx, trip, member["id"])
    tx.run("DELETE FROM bookings WHERE trip_id = ? AND member_id = ?", *key)


def settle(tx, trip_id, free_before=None, dropped=()):
    """Bring a trip up to date: hand out or offer free places, and send reminders now due.

    `free_before` is the number of free places before the change being settled, if there was one.
    `dropped` names people who have just given up a place.
    """
    trip = tx.one("SELECT * FROM trips WHERE id = ?", trip_id)
    if not is_open(tx, trip):
        return
    if is_late(tx, trip):
        _offer(tx, trip, free_before, list(dropped))
    else:
        _promote(tx, trip)
    send_due_reminders(tx, trip)


def _promote(tx, trip):
    tx.run("UPDATE bookings SET offered = 0 WHERE trip_id = ?", trip["id"])
    for person in listed(tx, trip["id"], "waiting"):
        if size(person["guest_name"]) <= free_places(tx, trip):
            _move_up(tx, trip, person["id"])
            audit.record(tx, "moved_up", member=person, trip_id=trip["id"])
            notices.send(tx, person, "promoted", trip, guest_name=person["guest_name"])


def _offer(tx, trip, free_before, news):
    """Late window: tell those waiting. Everyone again when another place frees up, otherwise
    only those not yet told. The trip's contacts hear about drop-outs and offers."""
    free = free_places(tx, trip)
    if free <= 0:
        tx.run("UPDATE bookings SET offered = 0 WHERE trip_id = ? AND offered = 1", trip["id"])
    else:
        another = free_before is not None and free > max(free_before, 0)
        for person in listed(tx, trip["id"], "waiting"):
            if another or not person["offered"]:
                notices.send(tx, person, "place_free", trip, guest_name=person["guest_name"],
                             position=position(tx, person))
                tx.run("UPDATE bookings SET offered = 1 WHERE trip_id = ? AND member_id = ?",
                       trip["id"], person["id"])
                news.append(person["name"])
    if news:
        notices.tell_contacts(tx, "organiser_alert", trip,
                              member_name=", ".join(dict.fromkeys(news)))


def trip_date(tx, trip):
    return clock.parse(trip["starts_at"]).astimezone(tx.settings.timezone).date()


def reminder_time(tx, trip):
    """`reminder_days` before the trip's date, at `reminder_hour` in club time."""
    day = trip_date(tx, trip) - timedelta(days=tx.settings.reminder_days)
    return datetime.combine(day, time(tx.settings.reminder_hour), tx.settings.timezone)


def send_due_reminders(tx, trip):
    """One per member per trip date. Late sign-ups and move-ups get theirs straight away."""
    if not is_open(tx, trip) or tx.moment < reminder_time(tx, trip):
        return
    date = trip_date(tx, trip).isoformat()
    for person in listed(tx, trip["id"], "going"):
        added = tx.run("INSERT OR IGNORE INTO reminders (trip_id, member_id, trip_date) "
                       "VALUES (?, ?, ?)", trip["id"], person["id"], date).rowcount
        if added:
            notices.send(tx, person, "reminder", trip, guest_name=person["guest_name"])


def forget_reminder(tx, trip, member_id):
    tx.run("DELETE FROM reminders WHERE trip_id = ? AND member_id = ? AND trip_date = ?",
           trip["id"], member_id, trip_date(tx, trip).isoformat())


def check_empty_places(tx, trip):
    """Once, `empty_place_alert_hours` before the start: is a place going to waste?"""
    lead = timedelta(hours=tx.settings.empty_place_alert_hours)
    if (not is_open(tx, trip) or trip["empty_checked_for"] == trip["starts_at"]
            or clock.parse(trip["starts_at"]) - tx.moment > lead):
        return
    tx.run("UPDATE trips SET empty_checked_for = starts_at WHERE id = ?", trip["id"])
    if free_places(tx, trip) > 0 and listed(tx, trip["id"], "waiting"):
        notices.tell_contacts(tx, "empty_place", trip)
