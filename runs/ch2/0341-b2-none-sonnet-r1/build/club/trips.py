"""Trips, sign-ups and the waiting list.

Each trip has one queue of sign-ups; the first `places` of them are going. So
a place that opens up is taken by the next person waiting without any extra
step. What needs doing is telling people whose side of the line changed.
"""
from . import messages, validate
from .clock import format_time
from .errors import ApiError
from .store import queue_email


def create(db, now, body):
    title = validate.text(body.get("title"), "title")
    starts_at = validate.future_time(body.get("starts_at"), now, "starts_at")
    places = validate.places(body.get("places"))
    return db.execute("INSERT INTO trips (title, starts_at, places) VALUES (?, ?, ?)",
                      (title, starts_at, places)).lastrowid


def update(db, now, trip_id, body):
    """Change a trip and tell the people it affects, one email each.

    If places are cut below the number going, those who signed up last move to
    the head of the waiting list.
    """
    trip = _open_trip(db, now, trip_id)
    unknown = set(body) - {"title", "starts_at", "places"}
    if unknown:
        raise ApiError(400, "Only title, starts_at and places can be changed")
    new = dict(trip)
    if "title" in body:
        new["title"] = validate.text(body["title"], "title")
    if "starts_at" in body:
        new["starts_at"] = validate.future_time(body["starts_at"], now, "starts_at")
    if "places" in body:
        new["places"] = validate.places(body["places"])

    db.execute("UPDATE trips SET title = ?, starts_at = ?, places = ? WHERE id = ?",
               (new["title"], new["starts_at"], new["places"], trip_id))

    details_changed = (new["title"], new["starts_at"]) != (trip["title"], trip["starts_at"])
    for position, person in enumerate(_queue(db, trip_id), start=1):
        was_going = position <= trip["places"]
        going = position <= new["places"]
        if details_changed or going != was_going:
            queue_email(db, person["email"], "trip-changed", *messages.trip_changed(
                person["name"], trip, new, was_going, going, position - new["places"]))


def cancel(db, now, trip_id):
    trip = _open_trip(db, now, trip_id)
    db.execute("UPDATE trips SET cancelled = 1 WHERE id = ?", (trip_id,))
    for person in _queue(db, trip_id):
        queue_email(db, person["email"], "trip-cancelled",
                    *messages.cancelled(person["name"], trip))


def sign_up(db, now, trip_id, member):
    """Join the queue. Asking again just returns where you already are."""
    trip = _open_trip(db, now, trip_id)
    status = _status(db, trip, member["id"])
    if status:
        return status
    db.execute("INSERT INTO signups (trip_id, member_id) VALUES (?, ?)", (trip_id, member["id"]))
    status = _status(db, trip, member["id"])
    queue_email(db, member["email"], "signup",
                *messages.signed_up(member["name"], trip, status.get("position")))
    return status


def drop_out(db, now, trip_id, member):
    trip = _open_trip(db, now, trip_id)
    if not _status(db, trip, member["id"]):
        raise ApiError(409, "You are not signed up for this trip")
    _leave(db, trip, member["id"])
    queue_email(db, member["email"], "dropout", *messages.dropped_out(member["name"], trip))


def withdraw_member(db, now, member_id):
    """Take someone off every trip still to come; returns those trips."""
    trips = db.execute(
        "SELECT t.* FROM trips t JOIN signups s ON s.trip_id = t.id"
        " WHERE s.member_id = ? AND t.starts_at > ? ORDER BY t.starts_at, t.id",
        (member_id, format_time(now))).fetchall()
    for trip in trips:
        _leave(db, trip, member_id)
    return [trip for trip in trips if not trip["cancelled"]]


def send_due_reminders(db, now, notice):
    """Remind everyone going on a trip that starts within `notice`.

    Someone who gets a place inside that window is reminded straight away, and
    a trip moved to a new time gets a new reminder.
    """
    due = db.execute(
        "SELECT * FROM trips WHERE NOT cancelled AND starts_at > ? AND starts_at <= ?",
        (format_time(now), format_time(now + notice))).fetchall()
    for trip in due:
        for person in _queue(db, trip["id"])[:trip["places"]]:
            if person["reminded_for"] == trip["starts_at"]:
                continue
            db.execute("UPDATE signups SET reminded_for = ? WHERE id = ?",
                       (trip["starts_at"], person["signup_id"]))
            queue_email(db, person["email"], "reminder",
                        *messages.reminder(person["name"], trip))


def list_all(db, member):
    trips = db.execute("SELECT * FROM trips ORDER BY starts_at, id").fetchall()
    return [_summary(db, trip, member) for trip in trips]


def view(db, trip_id, member):
    """One trip. Organisers also see who is going and who is waiting."""
    trip = _find(db, trip_id)
    result = _summary(db, trip, member)
    if member["organiser"]:
        people = [{"member_id": p["member_id"], "name": p["name"], "phone": p["phone"]}
                  for p in _queue(db, trip_id)]
        result["going"] = people[:trip["places"]]
        result["waiting"] = people[trip["places"]:]
    return result


def _summary(db, trip, member):
    count = db.execute("SELECT COUNT(*) FROM signups WHERE trip_id = ?", (trip["id"],)).fetchone()[0]
    status = _status(db, trip, member["id"]) or {}
    return {
        "id": trip["id"],
        "title": trip["title"],
        "starts_at": trip["starts_at"],
        "places": trip["places"],
        "places_taken": min(count, trip["places"]),
        "cancelled": bool(trip["cancelled"]),
        "my_status": status.get("status"),
        "my_position": status.get("position"),
    }


def _find(db, trip_id):
    trip = db.execute("SELECT * FROM trips WHERE id = ?", (trip_id,)).fetchone()
    if trip is None:
        raise ApiError(404, "No such trip")
    return trip


def _open_trip(db, now, trip_id):
    """A trip that can still be changed: not cancelled and not yet started."""
    trip = _find(db, trip_id)
    if trip["cancelled"]:
        raise ApiError(409, "This trip has been cancelled")
    if trip["starts_at"] <= format_time(now):
        raise ApiError(409, "This trip has already started")
    return trip


def _queue(db, trip_id):
    return db.execute(
        "SELECT s.id AS signup_id, s.reminded_for, m.id AS member_id, m.name, m.phone, m.email"
        " FROM signups s JOIN members m ON m.id = s.member_id"
        " WHERE s.trip_id = ? ORDER BY s.id", (trip_id,)).fetchall()


def _status(db, trip, member_id):
    """{"status": ...} as the API reports it, or None if not signed up."""
    for position, person in enumerate(_queue(db, trip["id"]), start=1):
        if person["member_id"] == member_id:
            if position <= trip["places"]:
                return {"status": "going"}
            return {"status": "waiting", "position": position - trip["places"]}
    return None


def _leave(db, trip, member_id):
    """Remove one sign-up and tell whoever gets the place as a result."""
    waiting = _queue(db, trip["id"])[trip["places"]:]
    had_place = _status(db, trip, member_id) == {"status": "going"}
    db.execute("DELETE FROM signups WHERE trip_id = ? AND member_id = ?", (trip["id"], member_id))
    if had_place and waiting and not trip["cancelled"]:
        queue_email(db, waiting[0]["email"], "promoted",
                    *messages.promoted(waiting[0]["name"], trip))
