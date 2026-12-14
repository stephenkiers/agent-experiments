"""Trips, sign-ups and the waiting list.

The queue for a trip is its sign-ups in the order they were made. The first
`places` of them are going and the rest are waiting, so a dropout or a change
in the number of places moves people without any extra bookkeeping. After such
a change, _announce_moves() works out who needs telling.
"""
from . import messages, validation
from .clock import format_iso
from .errors import Refused


def _find(conn, trip_id):
    trip = conn.execute("SELECT * FROM trips WHERE id = ?", (trip_id,)).fetchone()
    if trip is None:
        raise Refused(404, "no such trip")
    return trip


def _find_open(conn, now, trip_id):
    """A trip that can still be changed or booked."""
    trip = _find(conn, trip_id)
    if trip["cancelled"]:
        raise Refused(409, "this trip has been cancelled")
    if trip["starts_at"] <= now:
        raise Refused(409, "this trip has already started")
    return trip


def queue_for(conn, trip_id):
    """Everyone signed up, in order, with their contact details."""
    return conn.execute(
        "SELECT members.id, members.name, members.email, members.phone, "
        "       signups.id AS signup_id, signups.reminded_for "
        "FROM signups JOIN members ON members.id = signups.member_id "
        "WHERE trip_id = ? ORDER BY signups.id", (trip_id,)).fetchall()


def _status(queue, places, member_id):
    """('going', None), ('waiting', position) or (None, None)."""
    for index, person in enumerate(queue):
        if person["id"] == member_id:
            if index < places:
                return "going", None
            return "waiting", index - places + 1
    return None, None


def _announce_moves(conn, trip, queue_before, places_before):
    """Email anyone who has moved between the waiting list and a place."""
    queue = queue_for(conn, trip["id"])
    for person in queue:
        was, _ = _status(queue_before, places_before, person["id"])
        now_is, position = _status(queue, trip["places"], person["id"])
        if was == "waiting" and now_is == "going":
            messages.going(conn, person, trip)
        elif was == "going" and now_is == "waiting":
            messages.moved_to_waiting(conn, person, trip, position)


def describe(conn, trip, viewer):
    queue = queue_for(conn, trip["id"])
    status, position = _status(queue, trip["places"], viewer["id"])
    return {
        "id": trip["id"],
        "title": trip["title"],
        "starts_at": format_iso(trip["starts_at"]),
        "places": trip["places"],
        "places_taken": min(len(queue), trip["places"]),
        "cancelled": bool(trip["cancelled"]),
        "your_status": status,
        "your_position": position,
    }


def list_all(conn, viewer):
    rows = conn.execute("SELECT * FROM trips ORDER BY starts_at, id").fetchall()
    return [describe(conn, trip, viewer) for trip in rows]


def get(conn, viewer, trip_id):
    trip = _find(conn, trip_id)
    result = describe(conn, trip, viewer)
    if viewer["organiser"]:
        people = [{"member_id": p["id"], "name": p["name"], "phone": p["phone"]}
                  for p in queue_for(conn, trip_id)]
        result["going"] = people[:trip["places"]]
        result["waiting"] = people[trip["places"]:]
    return result


def create(conn, now, data):
    cursor = conn.execute(
        "INSERT INTO trips (title, starts_at, places) VALUES (?, ?, ?)",
        (validation.text(data, "title"),
         validation.future_time(data, "starts_at", now),
         validation.places(data)))
    return cursor.lastrowid


def update(conn, now, trip_id, data):
    old = _find_open(conn, now, trip_id)
    title, starts_at, places = old["title"], old["starts_at"], old["places"]
    if "title" in data:
        title = validation.text(data, "title")
    if "starts_at" in data:
        starts_at = validation.future_time(data, "starts_at", now)
    if "places" in data:
        places = validation.places(data)

    queue = queue_for(conn, trip_id)
    conn.execute("UPDATE trips SET title = ?, starts_at = ?, places = ? WHERE id = ?",
                 (title, starts_at, places, trip_id))
    trip = _find(conn, trip_id)
    if (title, starts_at) != (old["title"], old["starts_at"]):
        for person in queue:
            messages.trip_changed(conn, person, old, trip)
    _announce_moves(conn, trip, queue, old["places"])


def cancel(conn, now, trip_id):
    if _find(conn, trip_id)["cancelled"]:
        return  # cancelling twice is harmless and emails no one again
    trip = _find_open(conn, now, trip_id)
    conn.execute("UPDATE trips SET cancelled = 1 WHERE id = ?", (trip_id,))
    for person in queue_for(conn, trip_id):
        messages.trip_cancelled(conn, person, trip)


def sign_up(conn, now, member, trip_id):
    """Join the queue. Signing up again just reports where you already are."""
    trip = _find_open(conn, now, trip_id)
    added = conn.execute(
        "INSERT OR IGNORE INTO signups (trip_id, member_id) VALUES (?, ?)",
        (trip_id, member["id"])).rowcount
    status, position = _status(queue_for(conn, trip_id), trip["places"], member["id"])
    if added:
        if status == "going":
            messages.going(conn, member, trip)
        else:
            messages.waiting(conn, member, trip, position)
    if status == "going":
        return {"status": status}
    return {"status": status, "position": position}


def _leave(conn, trip, member_id):
    queue = queue_for(conn, trip["id"])
    deleted = conn.execute("DELETE FROM signups WHERE trip_id = ? AND member_id = ?",
                           (trip["id"], member_id)).rowcount
    if not trip["cancelled"]:
        _announce_moves(conn, trip, queue, trip["places"])
    return deleted


def drop_out(conn, now, member, trip_id):
    trip = _find_open(conn, now, trip_id)
    if not _leave(conn, trip, member["id"]):
        raise Refused(409, "you are not signed up for this trip")
    messages.dropped_out(conn, member, trip)


def release_places(conn, now, member_id):
    """Take a departing member off every trip that has not yet started."""
    upcoming = conn.execute(
        "SELECT trips.* FROM trips JOIN signups ON signups.trip_id = trips.id "
        "WHERE member_id = ? AND starts_at > ?", (member_id, now)).fetchall()
    for trip in upcoming:
        _leave(conn, trip, member_id)
