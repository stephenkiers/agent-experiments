"""Setting up, changing, cancelling and showing trips."""

from . import bookings, fields, notices
from .clock import format_utc
from .fields import Refused


def _future(app, value):
    starts_at = fields.time(value, "the start")
    if starts_at <= app.clock.now():
        raise fields.invalid("The start must be in the future.")
    return starts_at


def _meeting_point(value):
    """One line of text; empty means none. Unlike a missing field, null is refused."""
    if not isinstance(value, str):
        raise fields.invalid("Please give the meeting point as text.")
    return fields.text(value, "meeting point", required=False)


def _reserve_limit(value):
    """The most bookings that may wait; None for no limit."""
    if value is not None and (type(value) is not int or not 0 <= value <= 100000):
        raise fields.invalid(
            "Please give the waiting list limit as a whole number from 0 to 100000, or null.")
    return value


def create(app, organiser, body):
    title = fields.text(body.get("title"), "a title")
    starts_at = _future(app, body.get("starts_at"))
    places = fields.whole_number(body.get("places"), "places")
    meeting_point = _meeting_point(body.get("meeting_point", ""))
    reserve_limit = _reserve_limit(body.get("reserve_limit"))
    trip_id = app.db.run(
        "INSERT INTO trips (title, starts_at, places, meeting_point, reserve_limit)"
        " VALUES (?, ?, ?, ?, ?)",
        title, starts_at, places, meeting_point, reserve_limit).lastrowid
    app.db.run("INSERT INTO trip_contacts VALUES (?, ?)", trip_id, organiser["id"])
    notices.record(app, "trip_created", organiser, trip_id=trip_id)
    return trip_id


def copy(app, organiser, trip_id, body):
    """Set up a new trip like an old one. Bookings and cancellation are not carried over."""
    trip = bookings.find_trip(app, trip_id)
    starts_at = _future(app, body.get("starts_at"))
    new_id = app.db.run(
        "INSERT INTO trips (title, starts_at, places, meeting_point, reserve_limit)"
        " VALUES (?, ?, ?, ?, ?)",
        trip["title"], starts_at, trip["places"], trip["meeting_point"],
        trip["reserve_limit"]).lastrowid
    app.db.run(
        "INSERT INTO trip_contacts SELECT ?, member_id FROM trip_contacts WHERE trip_id = ?",
        new_id, trip_id)
    notices.record(app, "trip_created", organiser, trip_id=new_id)
    return new_id


def _organiser_ids(app, value):
    """A checked replacement list of contacts."""
    if not isinstance(value, list) or any(type(item) is not int for item in value):
        raise fields.invalid("Please give contacts as a list of organiser numbers.")
    organisers = {row["id"] for row in app.db.all(
        "SELECT id FROM members WHERE organiser AND active")}
    if not set(value) <= organisers:
        raise fields.invalid("Every contact must be a current organiser.")
    return sorted(set(value))


def change(app, organiser, trip_id, body):
    trip = bookings.find_trip(app, trip_id)
    bookings.check_open(app, trip)
    title, starts_at, places = trip["title"], trip["starts_at"], trip["places"]
    if "title" in body:
        title = fields.text(body["title"], "a title")
    if "starts_at" in body and fields.time(body["starts_at"], "the start") != trip["starts_at"]:
        starts_at = _future(app, body["starts_at"])
    if "places" in body:
        places = fields.whole_number(body["places"], "places")
    meeting_point = trip["meeting_point"]
    if "meeting_point" in body:
        meeting_point = _meeting_point(body["meeting_point"])
    reserve_limit = trip["reserve_limit"]
    if "reserve_limit" in body:
        reserve_limit = _reserve_limit(body["reserve_limit"])
    old_contacts = [row["id"] for row in notices.contacts_of(app, trip_id)]
    contacts = old_contacts
    if "contacts" in body:
        contacts = _organiser_ids(app, body["contacts"])
    if (title, starts_at, places, meeting_point, reserve_limit, contacts) == (
            trip["title"], trip["starts_at"], trip["places"], trip["meeting_point"],
            trip["reserve_limit"], old_contacts):
        return

    app.db.run(
        "UPDATE trips SET title = ?, starts_at = ?, places = ?, meeting_point = ?,"
        " reserve_limit = ? WHERE id = ?",
        title, starts_at, places, meeting_point, reserve_limit, trip_id)
    app.db.run("DELETE FROM trip_contacts WHERE trip_id = ?", trip_id)
    for member_id in contacts:
        app.db.run("INSERT INTO trip_contacts VALUES (?, ?)", trip_id, member_id)
    notices.record(app, "trip_changed", organiser, trip_id=trip_id)

    if starts_at != trip["starts_at"]:
        # Offers and reminders for the old time are now wrong; new ones follow.
        app.mail.abandon("trip_id = ? AND kind IN ('reminder', 'offer')", trip_id)
        app.db.run("DELETE FROM reminders WHERE trip_id = ?", trip_id)
        app.db.run("UPDATE trips SET announced_free = 0 WHERE id = ?", trip_id)
        _tell_everyone(app, "time_changed", trip_id,
                       old_time=notices.local_time(app, trip["starts_at"]))
    bookings.reconcile(app, trip_id)


def cancel(app, organiser, trip_id):
    trip = bookings.find_trip(app, trip_id)
    if trip["cancelled"]:
        return
    bookings.check_open(app, trip)
    app.db.run("UPDATE trips SET cancelled = 1 WHERE id = ?", trip_id)
    # A reminder still being sent has not reached its member: it is due again if the trip reopens.
    app.db.run(
        "DELETE FROM reminders WHERE trip_id = ? AND member_id IN"
        " (SELECT m.id FROM members m JOIN mail ON mail.recipient = m.email"
        "  WHERE mail.trip_id = ? AND mail.kind = 'reminder' AND mail.retrying)",
        trip_id, trip_id)
    app.mail.abandon("trip_id = ? AND kind IN ('reminder', 'offer', 'reopened')", trip_id)
    notices.record(app, "trip_cancelled", organiser, trip_id=trip_id)
    _tell_everyone(app, "cancelled", trip_id)


def reopen(app, organiser, trip_id):
    """Put a cancelled trip back on, with its bookings as they were."""
    trip = bookings.find_trip(app, trip_id)
    if not trip["cancelled"]:
        return
    if bookings.started(app, trip):
        raise Refused(409, "trip_started", "This trip has already started.")
    # An offer made before the cancellation no longer stands, so open places are offered afresh.
    app.db.run("UPDATE trips SET cancelled = 0, announced_free = 0 WHERE id = ?", trip_id)
    # Members removed while it was cancelled by an earlier version still have bookings.
    app.db.run(
        "DELETE FROM bookings WHERE trip_id = ?"
        " AND member_id IN (SELECT id FROM members WHERE NOT active)", trip_id)
    app.mail.abandon("trip_id = ? AND kind = 'cancelled'", trip_id)
    notices.record(app, "trip_reopened", organiser, trip_id=trip_id)
    _tell_everyone(app, "reopened", trip_id)
    bookings.reconcile(app, trip_id)


def _tell_everyone(app, kind, trip_id, **values):
    trip = bookings.find_trip(app, trip_id)
    for entry in bookings.entries(app, trip_id):
        notices.tell_about_trip(app, kind, trip, entry["email"], entry["name"], **values)


def listing(app, viewer, include_past):
    since = 0 if include_past else app.clock.now()
    rows = app.db.all("SELECT * FROM trips WHERE starts_at > ? ORDER BY starts_at, id", since)
    return [_summary(app, viewer, trip) for trip in rows]


def mine(app, viewer):
    """The upcoming trips the viewer is booked on, soonest first."""
    rows = app.db.all(
        f"SELECT * FROM trips WHERE {bookings.UPCOMING}"
        " AND id IN (SELECT trip_id FROM bookings WHERE member_id = ?)"
        " ORDER BY starts_at, id", app.clock.now(), viewer["id"])
    result = []
    for trip in rows:
        standing = bookings.standing(app, trip["id"], viewer["id"])
        result.append({
            "id": trip["id"],
            "title": trip["title"],
            "starts_at": format_utc(trip["starts_at"]),
            "meeting_point": trip["meeting_point"],
            **standing,  # status, and position if on the waiting list
            "status": _status(app, trip, standing),
        })
    return result


def _status(app, trip, standing):
    """A waiting member is shown as offered while there is a place to accept."""
    if standing["status"] == "waiting" and bookings.offer_open(app, trip):
        return "offered"
    return standing["status"]


def _summary(app, viewer, trip):
    me = bookings.standing(app, trip["id"], viewer["id"])
    if _status(app, trip, me) == "offered":
        me = {"status": "offered"}
    booking = bookings.booking_of(app, trip["id"], viewer["id"])
    return {
        "id": trip["id"],
        "title": trip["title"],
        "starts_at": format_utc(trip["starts_at"]),
        "places": trip["places"],
        "meeting_point": trip["meeting_point"],
        "reserve_limit": trip["reserve_limit"],
        "places_taken": bookings.places_taken(app, trip["id"]),
        "cancelled": bool(trip["cancelled"]),
        "contacts": [row["id"] for row in notices.contacts_of(app, trip["id"])],
        "me": me,
        "my_guest_name": booking["guest_name"] if booking else None,
    }


def stats(app):
    """The committee's monthly numbers. Upcoming means not started and not cancelled."""
    trips = app.db.all(f"SELECT * FROM trips WHERE {bookings.UPCOMING}", app.clock.now())
    return {
        "members": app.db.one("SELECT COUNT(*) AS n FROM members WHERE active")["n"],
        "upcoming_trips": len(trips),
        "places": sum(trip["places"] for trip in trips),
        "places_taken": sum(bookings.places_taken(app, trip["id"]) for trip in trips),
        "waiting": sum(len(bookings.entries(app, trip["id"], "waiting")) for trip in trips),
    }


def short_name(name):
    """'Mary Oakes' becomes 'Mary O.'"""
    words = name.split()
    return words[0] if len(words) == 1 else f"{words[0]} {words[-1][0]}."


def detail(app, viewer, trip_id):
    """Organisers see everything; members with a place see short names; others only counts."""
    trip = bookings.find_trip(app, trip_id)
    result = _summary(app, viewer, trip)
    if viewer["organiser"]:
        for status in ("going", "waiting"):
            result[status] = [
                {"member_id": e["member_id"], "name": e["name"], "phone": e["phone"],
                 "guest_name": e["guest_name"]}
                for e in bookings.entries(app, trip_id, status)]
    elif result["me"]["status"] == "going":
        names = []
        for entry in bookings.entries(app, trip_id, "going"):
            names.append({"name": short_name(entry["name"])})
            if entry["guest_name"]:
                names.append({"name": short_name(entry["name"]) + " + guest"})
        result["going"] = names
    return result
