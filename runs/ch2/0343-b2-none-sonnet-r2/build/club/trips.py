"""Trips, the sign-up queue for each, and the emails that changes cause."""

from . import mail, validate
from .clock import iso, readable
from .errors import Refused

REMINDER_LEAD = 24 * 60 * 60


def _find(db, trip_id):
    trip = db.execute("SELECT * FROM trips WHERE id = ?", (trip_id,)).fetchone()
    if not trip:
        raise Refused(404, "no such trip")
    return trip


def _find_open(db, now, trip_id):
    """A trip that can still be changed: not cancelled and not yet started."""
    trip = _find(db, trip_id)
    if trip["cancelled"]:
        raise Refused(409, "that trip has been cancelled")
    if trip["starts_at"] <= now:
        raise Refused(409, "that trip has already started")
    return trip


def _queue(db, trip_id):
    """Everyone signed up, in the order they joined."""
    return db.execute(
        "SELECT s.seq, s.member_id, s.reminded, m.name, m.phone, m.email, m.removed "
        "FROM signups s JOIN members m ON m.id = s.member_id "
        "WHERE s.trip_id = ? ORDER BY s.seq",
        (trip_id,),
    ).fetchall()


def _standing(places, queue, member_id):
    """('going', None), ('waiting', position) or (None, None)."""
    for index, row in enumerate(queue):
        if row["member_id"] == member_id:
            if index < places:
                return "going", None
            return "waiting", index - places + 1
    return None, None


def _going_ids(places, queue):
    return {row["member_id"] for row in queue[:places]}


def _when(trip):
    return f"{trip['title']} on {readable(trip['starts_at'])}"


def _tell(db, person, trip, subject, message, kind):
    if not person["removed"]:
        mail.queue(
            db,
            person["email"],
            f"{subject}: {trip['title']}",
            f"Hello {person['name']},\n\n{message}",
            kind,
        )


def _tell_promoted(db, trip, queue, previously_going):
    for person in queue[: trip["places"]]:
        if person["member_id"] not in previously_going:
            _tell(
                db, person, trip, "You have a place",
                f"A place has come free, and you are now going on {_when(trip)}. "
                f"If you can no longer come, please drop out so someone else can.",
                "promoted",
            )


# Reading

def _view(db, trip, viewer):
    queue = _queue(db, trip["id"])
    status, position = _standing(trip["places"], queue, viewer["id"])
    view = {
        "id": trip["id"],
        "title": trip["title"],
        "starts_at": iso(trip["starts_at"]),
        "places": trip["places"],
        "places_taken": min(len(queue), trip["places"]),
        "cancelled": bool(trip["cancelled"]),
        "my_status": status,
        "my_position": position,
    }
    return view, queue


def list_all(db, viewer):
    rows = db.execute("SELECT * FROM trips ORDER BY starts_at, id").fetchall()
    return {"trips": [_view(db, trip, viewer)[0] for trip in rows]}


def show(db, viewer, trip_id):
    trip = _find(db, trip_id)
    view, queue = _view(db, trip, viewer)
    if viewer["organiser"]:
        people = [
            {"member_id": p["member_id"], "name": p["name"], "phone": p["phone"]}
            for p in queue
        ]
        view["going"] = people[: trip["places"]]
        view["waiting"] = people[trip["places"]:]
    return view


# Organising

def create(db, now, body):
    title = validate.text(body, "title")
    starts_at = validate.future_time(body, "starts_at", now)
    places = validate.places(body)
    trip_id = db.execute(
        "INSERT INTO trips (title, starts_at, places) VALUES (?, ?, ?)",
        (title, starts_at, places),
    ).lastrowid
    return {"id": trip_id}


def change(db, now, viewer, trip_id, body):
    """Edit a trip and email everyone the edit affects, once each.

    Cutting the places moves the last to join back to the head of the waiting list.
    """
    old = _find_open(db, now, trip_id)
    unknown = set(body) - {"title", "starts_at", "places"}
    if unknown:
        raise Refused(400, f"cannot change: {', '.join(sorted(unknown))}")
    new = dict(old)
    if "title" in body:
        new["title"] = validate.text(body, "title")
    if "starts_at" in body:
        new["starts_at"] = validate.future_time(body, "starts_at", now)
    if "places" in body:
        new["places"] = validate.places(body)
    db.execute(
        "UPDATE trips SET title = :title, starts_at = :starts_at, places = :places "
        "WHERE id = :id",
        new,
    )

    queue = _queue(db, trip_id)
    before = _going_ids(old["places"], queue)
    after = _going_ids(new["places"], queue)
    news = []
    if new["title"] != old["title"]:
        news.append(f"'{old['title']}' is now called '{new['title']}'.")
    if new["starts_at"] != old["starts_at"]:
        news.append(
            f"It now starts on {readable(new['starts_at'])}, "
            f"not {readable(old['starts_at'])}."
        )
        # A new date deserves a new reminder.
        db.execute("UPDATE signups SET reminded = 0 WHERE trip_id = ?", (trip_id,))

    for index, person in enumerate(queue):
        member_id = person["member_id"]
        lines = list(news)
        subject, kind = "Trip changed", "changed"
        if member_id in after and member_id not in before:
            subject, kind = "You have a place", "promoted"
            lines.append(f"There are more places, and you are now going on {_when(new)}.")
        elif member_id in before and member_id not in after:
            subject, kind = "You are on the waiting list", "demoted"
            lines.append(
                f"We are sorry: there are now fewer places on {_when(new)}. You are "
                f"number {index - new['places'] + 1} on the waiting list."
            )
        if lines:
            _tell(db, person, new, subject, "\n".join(lines), kind)
    return _view(db, _find(db, trip_id), viewer)[0]


def cancel(db, now, viewer, trip_id):
    trip = _find_open(db, now, trip_id)
    db.execute("UPDATE trips SET cancelled = 1 WHERE id = ?", (trip_id,))
    for person in _queue(db, trip_id):
        _tell(
            db, person, trip, "Trip cancelled",
            f"We are sorry: {_when(trip)} has been cancelled.",
            "cancelled",
        )
    return _view(db, _find(db, trip_id), viewer)[0]


# Signing up and dropping out

def sign_up(db, now, member, trip_id):
    trip = _find_open(db, now, trip_id)
    if _standing(trip["places"], _queue(db, trip_id), member["id"])[0]:
        raise Refused(409, "you have already signed up for that trip")
    db.execute(
        "INSERT INTO signups (trip_id, member_id) VALUES (?, ?)", (trip_id, member["id"])
    )
    queue = _queue(db, trip_id)
    status, position = _standing(trip["places"], queue, member["id"])
    if status == "going":
        _tell(
            db, queue[-1], trip, "You are going",
            f"You have a place on {_when(trip)}.", "signup",
        )
        return {"status": status}
    _tell(
        db, queue[-1], trip, "You are on the waiting list",
        f"{_when(trip)} is full. You are number {position} on the waiting list, "
        f"and we will email you if a place comes free.",
        "waiting",
    )
    return {"status": status, "position": position}


def _leave(db, trip, member_id):
    """Take someone off a trip's queue and tell whoever moves up. Returns their row."""
    queue = _queue(db, trip["id"])
    leaver = next((p for p in queue if p["member_id"] == member_id), None)
    if not leaver:
        return None
    db.execute("DELETE FROM signups WHERE seq = ?", (leaver["seq"],))
    if not trip["cancelled"]:
        _tell_promoted(
            db, trip, _queue(db, trip["id"]), _going_ids(trip["places"], queue)
        )
    return leaver


def drop_out(db, now, member, trip_id):
    trip = _find_open(db, now, trip_id)
    leaver = _leave(db, trip, member["id"])
    if not leaver:
        raise Refused(409, "you are not signed up for that trip")
    _tell(
        db, leaver, trip, "You have dropped out",
        f"You are no longer signed up for {_when(trip)}.", "dropout",
    )
    return {}


def withdraw_everywhere(db, now, member_id):
    """Take a member off every trip that has not started."""
    upcoming = db.execute(
        "SELECT t.* FROM trips t JOIN signups s ON s.trip_id = t.id "
        "WHERE s.member_id = ? AND t.starts_at > ?",
        (member_id, now),
    ).fetchall()
    for trip in upcoming:
        _leave(db, trip, member_id)


# Timed work

def send_due_reminders(db, now):
    """Remind those going on trips starting within REMINDER_LEAD, once each."""
    due = db.execute(
        "SELECT * FROM trips WHERE cancelled = 0 AND starts_at > ? AND starts_at <= ?",
        (now, now + REMINDER_LEAD),
    ).fetchall()
    for trip in due:
        for person in _queue(db, trip["id"])[: trip["places"]]:
            if not person["reminded"]:
                _tell(
                    db, person, trip, "Reminder",
                    f"A reminder that you are going on {_when(trip)}.", "reminder",
                )
                db.execute(
                    "UPDATE signups SET reminded = 1 WHERE seq = ?", (person["seq"],)
                )
