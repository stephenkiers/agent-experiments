"""Trips, sign-ups and the emails about them.

Functions take an open database connection (`conn`) from the caller.
"""

from . import clock, mail, validation
from .errors import bad_request, conflict, not_found

REMINDER_LEAD = 24 * 60 * 60
EDITABLE = {"title", "starts_at", "places"}


# Reading

def _get(conn, trip_id):
    trip = conn.execute("SELECT * FROM trips WHERE id = ?", (trip_id,)).fetchone()
    if not trip:
        raise not_found("No such trip")
    return trip


def _get_open(conn, now, trip_id):
    """A trip that can still be changed: neither cancelled nor started."""
    trip = _get(conn, trip_id)
    if trip["cancelled"]:
        raise conflict("This trip has been cancelled")
    if trip["starts_at"] <= now:
        raise conflict("This trip has already started")
    return trip


def _queue(conn, trip_id):
    """Everyone signed up for a trip, first come first."""
    return conn.execute(
        "SELECT s.id AS signup_id, s.reminded, m.id AS member_id, m.name, m.phone, m.email"
        " FROM signups s JOIN members m ON m.id = s.member_id"
        " WHERE s.trip_id = ? ORDER BY s.id",
        (trip_id,),
    ).fetchall()


def _status(queue, places, member_id):
    """('going', None), ('waiting', position) or (None, None) if not signed up."""
    for index, person in enumerate(queue):
        if person["member_id"] == member_id:
            if index < places:
                return "going", None
            return "waiting", index - places + 1
    return None, None


def _view(trip, queue, viewer):
    view = {
        "id": trip["id"],
        "title": trip["title"],
        "starts_at": clock.to_iso(trip["starts_at"]),
        "places": trip["places"],
        "places_taken": min(len(queue), trip["places"]),
        "cancelled": bool(trip["cancelled"]),
    }
    view["my_status"], view["my_position"] = _status(queue, trip["places"], viewer["id"])
    return view


def list_trips(conn, viewer):
    rows = conn.execute("SELECT * FROM trips ORDER BY starts_at, id").fetchall()
    return {"trips": [_view(trip, _queue(conn, trip["id"]), viewer) for trip in rows]}


def get_trip(conn, viewer, trip_id):
    trip = _get(conn, trip_id)
    queue = _queue(conn, trip_id)
    view = _view(trip, queue, viewer)
    # Names and phone numbers are for organisers only.
    if viewer["organiser"]:
        people = [{key: p[key] for key in ("member_id", "name", "phone")} for p in queue]
        view["going"] = people[: trip["places"]]
        view["waiting"] = people[trip["places"]:]
    return view


# Emails

def _describe(trip):
    return f"{trip['title']}, {clock.to_words(trip['starts_at'])}"


def _tell(conn, person, trip, kind, subject, message):
    # A removed member has no address; they can still appear on old trips.
    if person["email"]:
        mail.queue(
            conn, person["email"], kind, f"{subject}: {trip['title']}",
            f"Hello {person['name']},\n\n{message}\n\nTrip: {_describe(trip)}",
        )


def _tell_moves(conn, trip, queue, old_places, new_queue, new_places):
    """Email those who were already signed up and have moved on or off the waiting list."""
    for person in new_queue:
        before, _ = _status(queue, old_places, person["member_id"])
        after, position = _status(new_queue, new_places, person["member_id"])
        if before == "waiting" and after == "going":
            _tell(conn, person, trip, "promoted", "You now have a place",
                  "A place has come free and it is yours. You are going. "
                  "If you can no longer come, please drop out so someone else can.")
        elif before == "going" and after == "waiting":
            _tell(conn, person, trip, "demoted", "You are now on the waiting list",
                  "Sorry: the number of places has been reduced. You are now number "
                  f"{position} on the waiting list, and we will email you if a place comes free.")


# Signing up and dropping out

def sign_up(conn, now, member, trip_id):
    trip = _get_open(conn, now, trip_id)
    if _status(_queue(conn, trip_id), trip["places"], member["id"])[0]:
        raise conflict("You are already signed up for this trip")
    conn.execute("INSERT INTO signups (trip_id, member_id) VALUES (?, ?)", (trip_id, member["id"]))
    status, position = _status(_queue(conn, trip_id), trip["places"], member["id"])
    if status == "going":
        _tell(conn, member, trip, "signup", "You're going", "You have a place on this trip.")
        return {"status": status}
    _tell(conn, member, trip, "waiting", "You're on the waiting list",
          f"This trip is full. You are number {position} on the waiting list, "
          "and we will email you if a place comes free.")
    return {"status": status, "position": position}


def _withdraw(conn, trip, member_id):
    """Remove one person from the queue and tell whoever moves up."""
    before = _queue(conn, trip["id"])
    conn.execute(
        "DELETE FROM signups WHERE trip_id = ? AND member_id = ?", (trip["id"], member_id)
    )
    _tell_moves(conn, trip, before, trip["places"], _queue(conn, trip["id"]), trip["places"])


def drop_out(conn, now, member, trip_id):
    trip = _get_open(conn, now, trip_id)
    if not _status(_queue(conn, trip_id), trip["places"], member["id"])[0]:
        raise conflict("You are not signed up for this trip")
    _withdraw(conn, trip, member["id"])
    _tell(conn, member, trip, "dropout", "You have dropped out",
          "You are no longer signed up for this trip.")


def withdraw_from_upcoming(conn, now, member_id):
    trips = conn.execute(
        "SELECT t.* FROM trips t JOIN signups s ON s.trip_id = t.id"
        " WHERE s.member_id = ? AND NOT t.cancelled AND t.starts_at > ?",
        (member_id, now),
    ).fetchall()
    for trip in trips:
        _withdraw(conn, trip, member_id)


# Organising

def create_trip(conn, now, body):
    values = (
        validation.text(body, "title"),
        validation.future_time(body, "starts_at", now),
        validation.places(body),
    )
    cursor = conn.execute("INSERT INTO trips (title, starts_at, places) VALUES (?, ?, ?)", values)
    return {"id": cursor.lastrowid}


def update_trip(conn, now, trip_id, body):
    """Change a trip.

    If places are cut below the number going, the last to sign up move to the
    front of the waiting list.
    """
    old = _get_open(conn, now, trip_id)
    unknown = set(body) - EDITABLE
    if unknown:
        raise bad_request(f"Unknown fields: {', '.join(sorted(unknown))}")
    new = dict(old)
    if "title" in body:
        new["title"] = validation.text(body, "title")
    if "starts_at" in body:
        new["starts_at"] = validation.future_time(body, "starts_at", now)
    if "places" in body:
        new["places"] = validation.places(body)
    conn.execute(
        "UPDATE trips SET title = :title, starts_at = :starts_at, places = :places WHERE id = :id",
        new,
    )
    if new["starts_at"] != old["starts_at"]:
        # A reminder already sent was for the wrong time.
        conn.execute("UPDATE signups SET reminded = 0 WHERE trip_id = ?", (trip_id,))

    queue = _queue(conn, trip_id)
    if (new["title"], new["starts_at"]) != (old["title"], old["starts_at"]):
        for person in queue:
            _tell(conn, person, new, "changed", "Trip details changed",
                  f"This trip was: {_describe(old)}.\nThe details are now as below.")
    _tell_moves(conn, new, queue, old["places"], queue, new["places"])


def cancel_trip(conn, now, trip_id):
    trip = _get_open(conn, now, trip_id)
    conn.execute("UPDATE trips SET cancelled = 1 WHERE id = ?", (trip_id,))
    for person in _queue(conn, trip_id):
        _tell(conn, person, trip, "cancelled", "Trip cancelled",
              "Sorry, this trip has been cancelled.")


# Reminders

def send_due_reminders(conn, now):
    """Remind each person going, once, from REMINDER_LEAD before the start.

    Someone who gets a place later than that is reminded straight away.
    """
    due = conn.execute(
        "SELECT * FROM trips WHERE NOT cancelled AND starts_at > ? AND starts_at <= ?",
        (now, now + REMINDER_LEAD),
    ).fetchall()
    for trip in due:
        for person in _queue(conn, trip["id"])[: trip["places"]]:
            if not person["reminded"]:
                _tell(conn, person, trip, "reminder", "Reminder",
                      "This is a reminder that you are going on this trip soon. "
                      "If you can no longer come, please drop out.")
                conn.execute(
                    "UPDATE signups SET reminded = 1 WHERE id = ?", (person["signup_id"],)
                )
