"""Trips, bookings, the waiting list and the timed emails.

A booking is one member plus, optionally, one guest. It takes one or two places
and is always wholly going or wholly waiting.

When places are free and people are waiting, `fill` decides what happens:
up to `late_window_hours` before the start they are moved up in order;
after that they are emailed and the first to accept gets the place.
"""

from datetime import datetime, time, timedelta

from . import clock, fields, mail
from .errors import Refused


# ---- Looking things up -------------------------------------------------------

def get(work, trip_id):
    trip = None
    if 0 < trip_id < 2**63:
        trip = work.one("SELECT * FROM trips WHERE id = ?", trip_id)
    if not trip:
        raise Refused(404, "There is no such trip.")
    return trip


def _started(work, trip):
    return work.now >= clock.parse(trip["starts_at"])


def _get_open(work, trip_id):
    """A trip that can still be changed: not cancelled and not yet started."""
    trip = get(work, trip_id)
    if trip["cancelled"]:
        raise Refused(409, "This trip has been cancelled.")
    if _started(work, trip):
        raise Refused(409, "This trip has already started.")
    return trip


def _bookings(work, trip_id, status=None):
    """Bookings with their member's details, in the order they were made."""
    return work.all(
        "SELECT b.*, m.name, m.email, m.phone FROM bookings b "
        "JOIN members m ON m.id = b.member_id "
        "WHERE b.trip_id = ? AND b.status = COALESCE(?, b.status) ORDER BY b.id",
        trip_id, status)


def _booking(work, trip_id, member_id):
    return work.one("SELECT * FROM bookings WHERE trip_id = ? AND member_id = ?",
                    trip_id, member_id)


def _size(booking):
    return 2 if booking["guest_name"] else 1


def _taken(work, trip_id):
    return sum(_size(b) for b in _bookings(work, trip_id, "going"))


def _free(work, trip):
    """Negative if an organiser has cut the places below the number going."""
    return trip["places"] - _taken(work, trip["id"])


def _someone_waiting_fits(work, trip_id, free):
    return any(_size(b) <= free for b in _bookings(work, trip_id, "waiting"))


def _status(work, booking):
    if booking["status"] == "going":
        return {"status": "going"}
    ahead = work.one("SELECT COUNT(*) FROM bookings "
                     "WHERE trip_id = ? AND status = 'waiting' AND id < ?",
                     booking["trip_id"], booking["id"])[0]
    return {"status": "waiting", "position": ahead + 1}


# ---- Filling free places -----------------------------------------------------

def fill(work, trip_id):
    """Call after anything that may have changed who fits on a trip."""
    trip = get(work, trip_id)
    if trip["cancelled"] or _started(work, trip):
        return
    free = _free(work, trip)
    late = work.now >= clock.parse(trip["starts_at"]) - timedelta(
        hours=work.config.late_window_hours)
    for booking in _bookings(work, trip_id, "waiting"):
        fits = _size(booking) <= free
        if not late:
            # A pair that does not fit keeps its turn; someone behind may fit.
            if fits:
                work.run("UPDATE bookings SET status = 'going', offered = 0 WHERE id = ?",
                         booking["id"])
                free -= _size(booking)
                mail.moved_up(work, booking, trip, booking)
        else:
            # Tell each person once; tell them again only if the room went and came back.
            if fits and not booking["offered"]:
                mail.offer(work, booking, trip, booking)
            work.run("UPDATE bookings SET offered = ? WHERE id = ?", fits, booking["id"])


# ---- What members (or organisers for them) do --------------------------------

def sign_up(work, trip_id, member, body, by_organiser):
    """Make a booking, or add, rename or remove the guest on an existing one.

    `guest_name` left out keeps the guest as it is; null or "" removes it.
    """
    trip = _get_open(work, trip_id)
    booking = _booking(work, trip_id, member["id"])
    guest = fields.text(body, "guest_name", required=False) or None
    if booking:
        if "guest_name" not in body or guest == booking["guest_name"]:
            return _status(work, booking)
        if guest and not booking["guest_name"]:
            _check_room_for_guest(work, trip, booking)
        work.run("UPDATE bookings SET guest_name = ? WHERE id = ?", guest, booking["id"])
    else:
        size = 2 if guest else 1
        free = _free(work, trip)
        # A newcomer never takes a place ahead of someone waiting who could have it.
        going = size <= free and not _someone_waiting_fits(work, trip_id, free)
        work.run("INSERT INTO bookings (trip_id, member_id, guest_name, status) "
                 "VALUES (?, ?, ?, ?)",
                 trip_id, member["id"], guest, "going" if going else "waiting")
    booking = _booking(work, trip_id, member["id"])
    mail.booked(work, member, trip, booking, _status(work, booking).get("position"), by_organiser)
    fill(work, trip_id)
    return _status(work, _booking(work, trip_id, member["id"]))


def _check_room_for_guest(work, trip, booking):
    free = _free(work, trip)
    if free < 1:
        raise Refused(409, "The trip is full, so a guest can't be added. "
                           "Your own booking has not changed.")
    if booking["status"] == "going" and _someone_waiting_fits(work, trip["id"], free):
        raise Refused(409, "The free place is being offered to the waiting list, so a guest "
                           "can't be added. Your own booking has not changed.")


def accept(work, trip_id, member):
    """Take a place that was offered to the waiting list."""
    trip = _get_open(work, trip_id)
    booking = _booking(work, trip_id, member["id"])
    if not booking:
        raise Refused(409, "You are not on the waiting list for this trip.")
    if booking["status"] == "waiting":
        if _size(booking) > _free(work, trip):
            raise Refused(409, "Sorry, there is no longer room. You are still on the waiting list.")
        work.run("UPDATE bookings SET status = 'going', offered = 0 WHERE id = ?", booking["id"])
        booking = _booking(work, trip_id, member["id"])
        mail.booked(work, member, trip, booking, None, by_organiser=False)
        fill(work, trip_id)
    return {"status": "going"}


def drop_out(work, trip_id, member, by_organiser):
    trip = _get_open(work, trip_id)
    booking = _booking(work, trip_id, member["id"])
    if not booking:
        raise Refused(409, "There is no booking on this trip to cancel.")
    work.run("DELETE FROM bookings WHERE id = ?", booking["id"])
    mail.dropped(work, member, trip, booking, by_organiser)
    fill(work, trip_id)
    return {}


def release_all(work, member_id):
    """Cancel a departing member's future bookings; returns the trips affected."""
    affected = work.all(
        "SELECT t.* FROM trips t JOIN bookings b ON b.trip_id = t.id "
        "WHERE b.member_id = ? AND NOT t.cancelled AND t.starts_at > ? ORDER BY t.starts_at",
        member_id, clock.fmt(work.now))
    for trip in affected:
        work.run("DELETE FROM bookings WHERE trip_id = ? AND member_id = ?",
                 trip["id"], member_id)
        fill(work, trip["id"])
    return affected


# ---- What organisers do ------------------------------------------------------

def _future_start(work, body):
    starts_at = fields.time(body, "starts_at")
    if starts_at <= work.now:
        raise Refused(400, "The trip must start in the future.")
    return clock.fmt(starts_at)


def create(work, body, organiser):
    cursor = work.run("INSERT INTO trips (title, starts_at, places) VALUES (?, ?, ?)",
                      fields.text(body, "title"), _future_start(work, body), fields.places(body))
    work.run("INSERT INTO contacts (trip_id, member_id) VALUES (?, ?)",
             cursor.lastrowid, organiser["id"])
    return {"id": cursor.lastrowid}


def update(work, trip_id, body):
    old = _get_open(work, trip_id)
    title = fields.text(body, "title") if "title" in body else old["title"]
    starts_at = _future_start(work, body) if "starts_at" in body else old["starts_at"]
    places = fields.places(body) if "places" in body else old["places"]
    if "contacts" in body:
        _set_contacts(work, trip_id, body["contacts"])
    work.run("UPDATE trips SET title = ?, starts_at = ?, places = ? WHERE id = ?",
             title, starts_at, places, trip_id)
    trip = get(work, trip_id)
    if starts_at != old["starts_at"]:
        # Remind again for the new time, unless that reminder would already be
        # overdue, in which case the "new time" email says all there is to say.
        if _reminder_time(work, starts_at) > work.now:
            work.run("DELETE FROM reminders WHERE trip_id = ?", trip_id)
        for booking in _bookings(work, trip_id):
            mail.time_changed(work, booking, trip, old["starts_at"])
    fill(work, trip_id)
    return {}


def _set_contacts(work, trip_id, ids):
    organisers = {row["id"] for row in
                  work.all("SELECT id FROM members WHERE organiser AND active")}
    if not isinstance(ids, list) or not all(type(i) is int and i in organisers for i in ids):
        raise Refused(400, "'contacts' must be a list of organisers' member ids.")
    work.run("DELETE FROM contacts WHERE trip_id = ?", trip_id)
    for member_id in set(ids):
        work.run("INSERT INTO contacts (trip_id, member_id) VALUES (?, ?)", trip_id, member_id)


def cancel(work, trip_id):
    if get(work, trip_id)["cancelled"]:
        return {}
    trip = _get_open(work, trip_id)
    work.run("UPDATE trips SET cancelled = 1 WHERE id = ?", trip_id)
    for booking in _bookings(work, trip_id):
        mail.cancelled(work, booking, trip)
    return {}


# ---- What people see ---------------------------------------------------------

def _short_name(name):
    """'Mary O'Brien' becomes 'Mary O.'."""
    parts = name.split()
    return f"{parts[0]} {parts[-1][0].upper()}." if len(parts) > 1 else name


def view(work, trip, viewer, detail=True):
    """A trip as `viewer` may see it. Phone numbers are for organisers only."""
    result = {"id": trip["id"], "title": trip["title"], "starts_at": trip["starts_at"],
              "places": trip["places"], "places_taken": _taken(work, trip["id"]),
              "cancelled": bool(trip["cancelled"])}
    mine = _booking(work, trip["id"], viewer["id"])
    result["my_booking"] = (
        {**_status(work, mine), "guest_name": mine["guest_name"]} if mine else None)
    if not detail:
        return result
    if viewer["organiser"]:
        for status in ("going", "waiting"):
            result[status] = [
                {"member_id": b["member_id"], "name": b["name"], "phone": b["phone"],
                 "guest_name": b["guest_name"]}
                for b in _bookings(work, trip["id"], status)]
        result["contacts"] = [row["member_id"] for row in work.all(
            "SELECT member_id FROM contacts WHERE trip_id = ? ORDER BY member_id", trip["id"])]
    elif mine and mine["status"] == "going":
        result["going"] = [
            {"name": _short_name(name)}
            for b in _bookings(work, trip["id"], "going")
            for name in (b["name"], b["guest_name"]) if name]
    return result


def listing(work, viewer, include_past):
    rows = work.all("SELECT * FROM trips WHERE ? OR starts_at > ? ORDER BY starts_at, id",
                    include_past, clock.fmt(work.now))
    return {"trips": [view(work, trip, viewer, detail=False) for trip in rows]}


# ---- Timed emails ------------------------------------------------------------

def _reminder_time(work, starts_at):
    """`reminder_hour` club time, `reminder_days` days before the trip's date."""
    tz = work.config.tz
    day = clock.parse(starts_at).astimezone(tz).date() - timedelta(days=work.config.reminder_days)
    return datetime.combine(day, time(work.config.reminder_hour), tz)


def send_due(work):
    """Send whatever has fallen due. Safe to call at any moment, any number of times."""
    for trip in work.all("SELECT * FROM trips WHERE NOT cancelled AND starts_at > ?",
                         clock.fmt(work.now)):
        if work.now >= _reminder_time(work, trip["starts_at"]):
            _send_reminders(work, trip)
        alert_from = clock.parse(trip["starts_at"]) - timedelta(
            hours=work.config.empty_place_alert_hours)
        if not trip["empty_alert_sent"] and work.now >= alert_from and _free(work, trip) > 0:
            _send_empty_alert(work, trip)


def _send_reminders(work, trip):
    for booking in _bookings(work, trip["id"], "going"):
        added = work.run("INSERT OR IGNORE INTO reminders (trip_id, member_id) VALUES (?, ?)",
                         trip["id"], booking["member_id"])
        if added.rowcount:
            mail.reminder(work, booking, trip, booking)


def _send_empty_alert(work, trip):
    contacts = work.all(
        "SELECT m.name, m.email FROM contacts c JOIN members m ON m.id = c.member_id "
        "WHERE c.trip_id = ? AND m.active AND m.organiser", trip["id"])
    recipients = [(c["email"], c["name"]) for c in contacts]
    waiting = len(_bookings(work, trip["id"], "waiting"))
    for address, name in recipients or [(work.config.club_contact, "organisers")]:
        mail.empty_places(work, address, name, trip, _free(work, trip), waiting)
    work.run("UPDATE trips SET empty_alert_sent = 1 WHERE id = ?", trip["id"])
