"""Trips, places and the waiting list. The club's rules live here.

* A booking is a member plus at most one named guest. It goes or waits as one.
* A free place goes to the first booking waiting that fits into what is free, so
  a pair can be passed over for a single person while staying first in line.
* In the last `late_window_hours` before a trip nobody is moved up. Everyone
  waiting is told, and the first to accept gets the place.
* Nothing ever takes a place away from someone, even if a trip is over-full.
"""

from datetime import timedelta

from . import mail, members
from .errors import Refused
from .fields import future_time, places, text
from .settings import format_time, parse_time

# ---- reading ----------------------------------------------------------------


def _trip(db, trip_id):
    row = None
    if 0 < trip_id < 2**63:
        row = db.execute("SELECT * FROM trips WHERE id = ?", (trip_id,)).fetchone()
    if row is None:
        raise Refused(404, "There is no such trip.")
    return row


def _bookings(db, trip_id):
    """Bookings with their member's details, oldest first."""
    return db.execute(
        "SELECT b.*, m.name, m.email, m.phone FROM bookings b "
        "JOIN members m ON m.id = b.member_id WHERE b.trip_id = ? ORDER BY b.id",
        (trip_id,),
    ).fetchall()


def _booking(db, trip_id, member_id):
    return db.execute(
        "SELECT * FROM bookings WHERE trip_id = ? AND member_id = ?", (trip_id, member_id)
    ).fetchone()


def _size(booking):
    return 2 if booking["guest_name"] else 1


def _taken(db, trip_id):
    return sum(_size(b) for b in _bookings(db, trip_id) if b["status"] == "going")


def _free(db, trip):
    """Places left. Negative if the trip is over-full."""
    return trip["places"] - _taken(db, trip["id"])


def _waiting(db, trip_id):
    return [b for b in _bookings(db, trip_id) if b["status"] == "waiting"]


def _started(app, trip):
    return app.now >= parse_time(trip["starts_at"])


def _late(app, trip):
    window = timedelta(hours=app.config.late_window_hours)
    return app.now >= parse_time(trip["starts_at"]) - window


def _require_open(app, trip):
    if trip["cancelled"]:
        raise Refused(409, "This trip has been cancelled.")
    if _started(app, trip):
        raise Refused(409, "This trip has already started.")


def _status(db, trip_id, member_id):
    booking = _booking(db, trip_id, member_id)
    if booking["status"] == "going":
        return {"status": "going"}
    ahead = [b for b in _waiting(db, trip_id) if b["id"] < booking["id"]]
    return {"status": "waiting", "position": len(ahead) + 1}


def _short_name(name):
    """'Mary Olsen' becomes 'Mary O.'"""
    parts = name.split()
    return parts[0] if len(parts) == 1 else f"{parts[0]} {parts[-1][0].upper()}."


def _view(app, trip, viewer):
    db = app.db
    mine = _booking(db, trip["id"], viewer["id"])
    return {
        "id": trip["id"],
        "title": trip["title"],
        "starts_at": trip["starts_at"],
        "places": trip["places"],
        "places_taken": _taken(db, trip["id"]),
        "cancelled": bool(trip["cancelled"]),
        "my_booking": mine and {
            **_status(db, trip["id"], viewer["id"]), "guest_name": mine["guest_name"]
        },
    }


def listing(app, viewer, include_past):
    rows = app.db.execute("SELECT * FROM trips ORDER BY starts_at, id").fetchall()
    return {"trips": [
        _view(app, t, viewer) for t in rows if include_past or not _started(app, t)
    ]}


def show(app, viewer, trip_id):
    trip = _trip(app.db, trip_id)
    result = _view(app, trip, viewer)
    bookings = _bookings(app.db, trip_id)
    if viewer["organiser"]:
        for status in ("going", "waiting"):
            result[status] = [
                {"member_id": b["member_id"], "name": b["name"], "phone": b["phone"],
                 "guest_name": b["guest_name"]}
                for b in bookings if b["status"] == status
            ]
    elif result["my_booking"] and result["my_booking"]["status"] == "going":
        result["going"] = [
            {"name": _short_name(b["name"]),
             "guest_name": b["guest_name"] and _short_name(b["guest_name"])}
            for b in bookings
            if b["status"] == "going" and b["member_id"] != viewer["id"]
        ]
    return result


# ---- emails -----------------------------------------------------------------


def _tell(app, person, trip, kind, subject, message):
    """Email one member about one trip. `person` needs a name and an email."""
    start = mail.when(parse_time(trip["starts_at"]), app.config.timezone)
    mail.queue(
        app.db, person["email"], kind, f"{subject}: {trip['title']}",
        f"Hello {person['name']},\n\n{message}\n\nTrip: {trip['title']}\nStarts: {start}",
    )


def _tell_booking(app, trip, member, actor, lead=None):
    """Confirm where a member's booking now stands."""
    booking = _booking(app.db, trip["id"], member["id"])
    status = _status(app.db, trip["id"], member["id"])
    guest = f" with your guest {booking['guest_name']}" if booking["guest_name"] else ""
    if status["status"] == "going":
        kind, subject = "booking", "You have a place"
        message = f"You have a place{guest}."
    else:
        kind, subject = "waiting", "You are on the waiting list"
        message = f"You are number {status['position']} on the waiting list{guest}."
        if _late(app, trip) and _free(app.db, trip) >= _size(booking):
            message += (
                " There is room for you now: log in and accept it. "
                "The first person to accept gets it."
            )
    if lead:
        message = f"{lead}\n{message}"
    if actor["id"] != member["id"]:
        message = f"{actor['name']}, an organiser, made this change for you.\n{message}"
    _tell(app, member, trip, kind, subject, message)


# ---- moving people up -------------------------------------------------------


def _fill(app, trip_id, free_before):
    """Call after any change to a trip, with the free places from before it."""
    db = app.db
    trip = _trip(db, trip_id)
    if trip["cancelled"] or _started(app, trip):
        return
    free = _free(db, trip)

    if not _late(app, trip):
        for booking in _waiting(db, trip_id):
            if _size(booking) <= free:
                free -= _size(booking)
                db.execute(
                    "UPDATE bookings SET status = 'going' WHERE id = ?", (booking["id"],)
                )
                guest = f" and your guest {booking['guest_name']}" if booking["guest_name"] else ""
                _tell(
                    app, booking, trip, "promoted", "A place has come free",
                    f"Good news: you{guest} have moved off the waiting list and have a place. "
                    "If you can't come, please drop out so someone else can.",
                )
    elif free > 0 and free > free_before:
        for booking in _waiting(db, trip_id):
            message = (
                f"There {'is 1 free place' if free == 1 else f'are {free} free places'}. "
                "It is close to the trip, so nobody is moved up automatically. "
            )
            if _size(booking) <= free:
                message += "Log in and accept if you want to come; the first to accept gets it."
            else:
                message += (
                    "You are booked with a guest, so you need 2. You can accept if 2 come "
                    "free, or remove your guest and accept now."
                )
            _tell(app, booking, trip, "offer", "A place is free", message)


# ---- members' actions -------------------------------------------------------


def _subject_of(app, actor, body):
    """Whom the action is for: the caller, or a member an organiser names."""
    member_id = body.get("member_id", actor["id"])
    if member_id != actor["id"] and not actor["organiser"]:
        raise Refused(403, "Only an organiser can do that for someone else.")
    return members.get(app.db, member_id)


def _guest(body):
    if body.get("guest_name") in (None, ""):
        return None
    return text(body, "guest_name", maximum=100)


def sign_up(app, actor, trip_id, body):
    """Sign up, or change the guest on an existing booking.

    For an existing booking, leaving out guest_name changes nothing and a null
    guest_name removes the guest.
    """
    db = app.db
    trip = _trip(db, trip_id)
    member = _subject_of(app, actor, body)
    _require_open(app, trip)
    booking = _booking(db, trip_id, member["id"])
    if booking is None:
        _book(app, actor, trip, member, _guest(body))
    elif "guest_name" in body:
        if body["guest_name"] == "":
            raise Refused(400, "To remove a guest, send 'guest_name' as null.")
        _change_guest(app, actor, trip, member, booking, _guest(body))
    return _status(db, trip_id, member["id"])


def _book(app, actor, trip, member, guest):
    db = app.db
    size = 2 if guest else 1
    free = _free(db, trip)
    # Take a place only if it isn't already on offer to someone who is waiting.
    queue_has_claim = any(_size(b) <= free for b in _waiting(db, trip["id"]))
    status = "going" if size <= free and not queue_has_claim else "waiting"
    db.execute(
        "INSERT INTO bookings (trip_id, member_id, status, guest_name) VALUES (?, ?, ?, ?)",
        (trip["id"], member["id"], status, guest),
    )
    _tell_booking(app, trip, member, actor)


def _change_guest(app, actor, trip, member, booking, guest):
    db = app.db
    old = booking["guest_name"]
    if guest == old:
        return
    free = _free(db, trip)
    if guest and not old:
        if free < 1:
            raise Refused(409, "The trip is full, so a guest can't be added. "
                               "Your booking has not changed.")
        if booking["status"] == "going" and any(
            _size(b) <= free for b in _waiting(db, trip["id"])
        ):
            raise Refused(409, "People are waiting for that place, so a guest can't be "
                               "added. Your booking has not changed.")
    db.execute("UPDATE bookings SET guest_name = ? WHERE id = ?", (guest, booking["id"]))
    lead = f"Your guest is now {guest}." if guest else f"Your guest {old} has been removed."
    _tell_booking(app, trip, member, actor, lead)
    _fill(app, trip["id"], free)


def accept(app, actor, trip_id, body):
    """Take a free place from the waiting list."""
    db = app.db
    trip = _trip(db, trip_id)
    member = _subject_of(app, actor, body)
    _require_open(app, trip)
    booking = _booking(db, trip_id, member["id"])
    if booking is None:
        raise Refused(409, "You are not on the waiting list for this trip.")
    if booking["status"] == "waiting":
        if _size(booking) > _free(db, trip):
            raise Refused(409, "Sorry, there is no room for your booking at the moment.")
        db.execute("UPDATE bookings SET status = 'going' WHERE id = ?", (booking["id"],))
        _tell_booking(app, trip, member, actor)
    return {"status": "going"}


def drop_out(app, actor, trip_id, body):
    db = app.db
    trip = _trip(db, trip_id)
    member = _subject_of(app, actor, body)
    _require_open(app, trip)
    booking = _booking(db, trip_id, member["id"])
    if booking is None:
        raise Refused(409, "There is no booking on this trip to cancel.")
    free = _free(db, trip)
    db.execute("DELETE FROM bookings WHERE id = ?", (booking["id"],))
    guest = f" and your guest {booking['guest_name']}" if booking["guest_name"] else ""
    message = f"You{guest} have been taken off this trip."
    if actor["id"] != member["id"]:
        message = f"{actor['name']}, an organiser, made this change for you.\n{message}"
    _tell(app, member, trip, "dropout", "You have dropped out", message)
    _fill(app, trip_id, free)
    return {}


def release_member(app, member_id):
    """Take a removed member off upcoming trips. Returns those trips' titles."""
    titles = []
    rows = app.db.execute(
        "SELECT t.* FROM bookings b JOIN trips t ON t.id = b.trip_id "
        "WHERE b.member_id = ? AND NOT t.cancelled ORDER BY t.starts_at, t.id",
        (member_id,),
    ).fetchall()
    for trip in rows:
        if _started(app, trip):
            continue  # history is kept
        free = _free(app.db, trip)
        app.db.execute(
            "DELETE FROM bookings WHERE trip_id = ? AND member_id = ?", (trip["id"], member_id)
        )
        _fill(app, trip["id"], free)
        titles.append(trip["title"])
    return titles


# ---- organisers' actions ----------------------------------------------------


def create(app, body):
    trip_id = app.db.execute(
        "INSERT INTO trips (title, starts_at, places) VALUES (?, ?, ?)",
        (
            text(body, "title", maximum=200),
            format_time(future_time(body, "starts_at", app.now)),
            places(body),
        ),
    ).lastrowid
    return {"id": trip_id}


def change(app, trip_id, body):
    db = app.db
    old = _trip(db, trip_id)
    _require_open(app, old)
    new = dict(old)
    if "title" in body:
        new["title"] = text(body, "title", maximum=200)
    if "starts_at" in body:
        new["starts_at"] = format_time(future_time(body, "starts_at", app.now))
    if "places" in body:
        new["places"] = places(body)
    free = _free(db, old)
    db.execute(
        "UPDATE trips SET title = :title, starts_at = :starts_at, places = :places "
        "WHERE id = :id",
        new,
    )

    changes = []
    if new["title"] != old["title"]:
        changes.append(f"It was called '{old['title']}' and is now '{new['title']}'.")
    if new["starts_at"] != old["starts_at"]:
        was = mail.when(parse_time(old["starts_at"]), app.config.timezone)
        changes.append(f"The date or time has changed. It was {was}.")
    if changes:
        for booking in _bookings(db, trip_id):
            _tell(app, booking, new, "trip_changed", "Trip changed", "\n".join(changes))
    _fill(app, trip_id, free)
    return {}


def cancel(app, trip_id):
    trip = _trip(app.db, trip_id)
    if trip["cancelled"]:
        return {}
    _require_open(app, trip)
    app.db.execute("UPDATE trips SET cancelled = 1 WHERE id = ?", (trip_id,))
    for booking in _bookings(app.db, trip_id):
        _tell(app, booking, trip, "cancelled", "Trip cancelled",
              "Sorry, this trip has been cancelled.")
    return {}
