"""Trips, sign-ups, the waiting list and reminders."""

from . import notices, validate
from .clock import to_iso
from .config import REMINDER_BEFORE_TRIP
from .errors import Refused


# --- the queue ---------------------------------------------------------------

def roster(db, trip):
    """(going, waiting): the members signed up for a trip, in queue order."""
    queue = db.execute(
        "SELECT members.*, signups.id AS signup_id, reminded FROM signups "
        "JOIN members ON members.id = member_id WHERE trip_id = ? ORDER BY signups.id",
        (trip["id"],),
    ).fetchall()
    return queue[:trip["places"]], queue[trip["places"]:]


def _status(db, trip, member_id):
    """("going", None), ("waiting", position) or (None, None)."""
    going, waiting = roster(db, trip)
    if any(m["id"] == member_id for m in going):
        return "going", None
    for position, member in enumerate(waiting, start=1):
        if member["id"] == member_id:
            return "waiting", position
    return None, None


def _ids(members):
    return {m["id"] for m in members}


def _announce_moves(db, trip, had_place, had_waited):
    """Email everyone who has moved on or off the waiting list.

    `had_place` and `had_waited` are ids from before the change. Returns the
    ids of the people emailed.
    """
    going, waiting = roster(db, trip)
    moved = set()
    for member in going:
        if member["id"] in had_waited:
            notices.promoted(db, member, trip)
            moved.add(member["id"])
    for position, member in enumerate(waiting, start=1):
        if member["id"] in had_place:
            notices.moved_to_waiting(db, member, trip, position)
            moved.add(member["id"])
    return moved


def _withdraw(db, trip, member_id):
    """Take a member out of a trip's queue, promoting whoever is next."""
    going, waiting = roster(db, trip)
    db.execute("DELETE FROM signups WHERE trip_id = ? AND member_id = ?",
               (trip["id"], member_id))
    if not trip["cancelled"]:
        _announce_moves(db, trip, _ids(going), _ids(waiting))


def withdraw_everywhere(db, member_id, now):
    """Take a member off all trips still to come. Returns the live ones."""
    upcoming = db.execute(
        "SELECT trips.* FROM trips JOIN signups ON trip_id = trips.id "
        "WHERE member_id = ? AND starts_at > ? ORDER BY starts_at",
        (member_id, now),
    ).fetchall()
    for trip in upcoming:
        _withdraw(db, trip, member_id)
    return [trip for trip in upcoming if not trip["cancelled"]]


# --- reminders ---------------------------------------------------------------

def send_due_reminders(db, now):
    """Remind everyone with a place on a trip that starts soon, once each."""
    soon = db.execute(
        "SELECT * FROM trips WHERE cancelled = 0 AND starts_at > ? AND starts_at <= ?",
        (now, now + int(REMINDER_BEFORE_TRIP.total_seconds())),
    ).fetchall()
    for trip in soon:
        going, _ = roster(db, trip)
        for member in going:
            if not member["reminded"]:
                notices.reminder(db, member, trip)
                db.execute("UPDATE signups SET reminded = 1 WHERE id = ?",
                           (member["signup_id"],))


# --- requests ----------------------------------------------------------------

def _find(db, trip_id):
    trip = db.execute("SELECT * FROM trips WHERE id = ?", (trip_id,)).fetchone()
    if not trip:
        raise Refused(404, "no such trip")
    return trip


def _find_open(request, trip_id):
    """A trip that can still be changed: not cancelled and not yet started."""
    trip = _find(request.db, trip_id)
    if trip["cancelled"]:
        raise Refused(409, "this trip has been cancelled")
    if trip["starts_at"] <= request.now:
        raise Refused(409, "this trip has already started")
    return trip


def _describe(request, trip):
    going, _ = roster(request.db, trip)
    status, position = _status(request.db, trip, request.member["id"])
    return {
        "id": trip["id"],
        "title": trip["title"],
        "starts_at": to_iso(trip["starts_at"]),
        "places": trip["places"],
        "places_taken": len(going),
        "cancelled": bool(trip["cancelled"]),
        "my_status": status,
        "my_position": position,
    }


def create(request):
    title = validate.text(request.body, "title")
    starts_at = validate.future_time(request.body, "starts_at", request.now)
    places = validate.places(request.body)
    trip_id = request.db.execute(
        "INSERT INTO trips (title, starts_at, places) VALUES (?, ?, ?)",
        (title, starts_at, places),
    ).lastrowid
    return 201, {"id": trip_id}


def update(request, trip_id):
    db, body = request.db, request.body
    old = _find_open(request, trip_id)
    unknown = set(body) - {"title", "starts_at", "places"}
    if unknown:
        raise Refused(400, "only title, starts_at and places can be changed")

    title = validate.text(body, "title") if "title" in body else old["title"]
    starts_at = old["starts_at"]
    if "starts_at" in body:
        starts_at = validate.future_time(body, "starts_at", request.now)
    places = validate.places(body) if "places" in body else old["places"]

    going, waiting = roster(db, old)
    db.execute("UPDATE trips SET title = ?, starts_at = ?, places = ? WHERE id = ?",
               (title, starts_at, places, old["id"]))
    if starts_at != old["starts_at"]:
        db.execute("UPDATE signups SET reminded = 0 WHERE trip_id = ?", (old["id"],))
    new = _find(db, old["id"])

    moved = _announce_moves(db, new, _ids(going), _ids(waiting))
    if (title, starts_at) != (old["title"], old["starts_at"]):
        for member in going + waiting:
            if member["id"] not in moved:
                notices.changed(db, member, old, new)
    return 200, {}


def cancel(request, trip_id):
    db = request.db
    trip = _find_open(request, trip_id)
    db.execute("UPDATE trips SET cancelled = 1 WHERE id = ?", (trip["id"],))
    going, waiting = roster(db, trip)
    for member in going + waiting:
        notices.cancelled(db, member, trip)
    return 200, {}


def list_all(request):
    rows = request.db.execute("SELECT * FROM trips ORDER BY starts_at, id").fetchall()
    return 200, {"trips": [_describe(request, trip) for trip in rows]}


def show(request, trip_id):
    trip = _find(request.db, trip_id)
    reply = _describe(request, trip)
    if request.member["organiser"]:
        going, waiting = roster(request.db, trip)
        for key, members in (("going", going), ("waiting", waiting)):
            reply[key] = [
                {"member_id": m["id"], "name": m["name"], "phone": m["phone"]}
                for m in members
            ]
    return 200, reply


def sign_up(request, trip_id):
    db, member = request.db, request.member
    trip = _find_open(request, trip_id)
    if _status(db, trip, member["id"])[0]:
        raise Refused(409, "you are already signed up for this trip")
    db.execute("INSERT INTO signups (trip_id, member_id) VALUES (?, ?)",
               (trip["id"], member["id"]))
    status, position = _status(db, trip, member["id"])
    if status == "going":
        notices.going(db, member, trip)
        return 200, {"status": status}
    notices.waiting(db, member, trip, position)
    return 200, {"status": status, "position": position}


def drop_out(request, trip_id):
    db, member = request.db, request.member
    trip = _find_open(request, trip_id)
    if not _status(db, trip, member["id"])[0]:
        raise Refused(409, "you are not signed up for this trip")
    _withdraw(db, trip, member["id"])
    notices.dropped_out(db, member, trip)
    return 200, {}
