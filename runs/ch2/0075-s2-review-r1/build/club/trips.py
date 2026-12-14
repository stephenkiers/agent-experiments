"""Trips, places, waiting lists and the emails about them.

The rules for a free place:
- Until the "late window" before the start, it goes to whoever has waited
  longest, automatically.
- Inside the window, everyone waiting is told, and the first to accept gets it.
"""

from datetime import datetime, timedelta, timezone

from . import clock, history, messages, validation
from .errors import Refused

DETAIL_LIMITS = {  # optional trip fields, and their longest length
    "meeting_point": 300, "leader": 200, "distance": 100, "difficulty": 100,
    "back_by": 100, "what_to_bring": 2000, "description": 4000,
}
MULTILINE = {"what_to_bring", "description"}
# Changes people need to hear about. Correcting a title or wording is not one.
ANNOUNCED = ("starts_at", "meeting_point", "distance", "difficulty", "back_by", "what_to_bring")


# Reading

def _find(db, trip_id):
    trip = db.execute("SELECT * FROM trips WHERE id = ?", (trip_id,)).fetchone()
    if trip is None:
        raise Refused(404, "no such trip")
    return trip


def _signups(db, trip_id):
    """Everyone signed up, in sign-up order, with their member details."""
    return db.execute(
        "SELECT members.id AS id, name, phone, email, status, seq FROM signups"
        " JOIN members ON members.id = member_id WHERE trip_id = ? ORDER BY seq",
        (trip_id,),
    ).fetchall()


def _waiting(db, trip_id):
    return [p for p in _signups(db, trip_id) if p["status"] == "waiting"]


def _statuses(db, trip_id):
    """{member_id: ("going", None) or ("waiting", position)}"""
    result, position = {}, 0
    for person in _signups(db, trip_id):
        if person["status"] == "going":
            result[person["id"]] = ("going", None)
        else:
            position += 1
            result[person["id"]] = ("waiting", position)
    return result


def _free(db, trip_id):
    going = sum(status == "going" for status, _ in _statuses(db, trip_id).values())
    return max(_find(db, trip_id)["places"] - going, 0)


def _reply_status(db, trip_id, member_id):
    status, position = _statuses(db, trip_id)[member_id]
    return {"status": status} if status == "going" else {"status": status, "position": position}


def _summary(db, trip, viewer_id):
    statuses = _statuses(db, trip["id"])
    status, position = statuses.get(viewer_id, (None, None))
    result = {key: trip[key] for key in ("id", "title", "starts_at", "places", *DETAIL_LIMITS)}
    result.update(
        places_taken=sum(s == "going" for s, _ in statuses.values()),
        cancelled=bool(trip["cancelled"]),
        your_status=status,
        your_position=position,
    )
    return result


def list_trips(app, db, viewer, when):
    """upcoming (the default), cancelled (but not yet due) or past."""
    queries = {
        "upcoming": "starts_at > ? AND cancelled = 0 ORDER BY starts_at, id",
        "cancelled": "starts_at > ? AND cancelled = 1 ORDER BY starts_at, id",
        "past": "starts_at <= ? ORDER BY starts_at DESC, id DESC",
    }
    if when not in queries:
        raise Refused(400, "when must be upcoming, past or cancelled")
    rows = db.execute(
        f"SELECT * FROM trips WHERE {queries[when]}", (clock.stamp(app.clock.now()),)
    ).fetchall()
    return [_summary(db, trip, viewer["id"]) for trip in rows]


def show(db, trip_id, viewer):
    trip = _find(db, trip_id)
    result = _summary(db, trip, viewer["id"])
    if viewer["organiser"]:
        for status in ("going", "waiting"):
            result[status] = [
                {"member_id": p["id"], "name": p["name"], "phone": p["phone"]}
                for p in _signups(db, trip_id) if p["status"] == status
            ]
    return result


# Times

def _is_late(app, trip):
    window = timedelta(hours=app.config.late_window_hours)
    return clock.parse(trip["starts_at"]) - app.clock.now() <= window


def reminder_time(config, trip):
    """reminder_days before the trip, at reminder_hour, by the club's clock."""
    day = clock.parse(trip["starts_at"]).astimezone(config.zone).date()
    day -= timedelta(days=config.reminder_days)
    local = datetime(day.year, day.month, day.day, config.reminder_hour, tzinfo=config.zone)
    return local.astimezone(timezone.utc)


def _reminder_due(app, trip):
    now = app.clock.now()
    return (not trip["cancelled"] and now < clock.parse(trip["starts_at"])
            and reminder_time(app.config, trip) <= now)


def _mark_reminded(db, trip_id, member_id):
    """True if this member had not been reminded about the trip yet."""
    return db.execute(
        "INSERT OR IGNORE INTO reminders_sent VALUES (?, ?)", (trip_id, member_id)
    ).rowcount == 1


def _forget_reminder(db, trip_id, member_id=None):
    db.execute(
        "DELETE FROM reminders_sent WHERE trip_id = ? AND member_id = coalesce(?, member_id)",
        (trip_id, member_id),
    )


# Emails

def _member(db, member_id):
    return db.execute("SELECT * FROM members WHERE id = ?", (member_id,)).fetchone()


def _tell(app, db, key, trip_id, member_id, *extra):
    """Email one person about a trip.

    If they have a place and their reminder is already due, this email is the
    reminder too, so they don't get two at once.
    """
    trip = _find(db, trip_id)
    status, position = _statuses(db, trip_id).get(member_id, (None, None))
    reminder = (status == "going" and _reminder_due(app, trip)
                and _mark_reminded(db, trip_id, member_id))
    lines = list(extra)
    if status == "waiting" and key != "place-available":
        lines.append(f"You are number {position} on the waiting list.")
        if _is_late(app, trip) and _free(db, trip_id):
            lines.append("A place is free now. Log in and accept it if you can come: "
                         "the first to accept gets it.")
    if key == "place-available":
        lines.append(f"To accept, log in at {app.config.login_url}")
    app.messages.send(db, key, _member(db, member_id), trip=trip, extra=lines, reminder=reminder)


def _tell_organisers(app, db, trip_id, actor, member_id, news):
    """Tell the organisers, apart from whoever did it or had it happen to them."""
    organisers = db.execute(
        "SELECT * FROM members WHERE organiser = 1 AND removed = 0 AND id NOT IN (?, ?)",
        (actor["id"], member_id),
    ).fetchall()
    trip = _find(db, trip_id)
    for organiser in organisers:
        app.messages.send(db, "organiser-notice", organiser, trip=trip, extra=[news])


def _offer_free_places(app, db, trip_id, free_before):
    """In the late window, tell everyone waiting that more places have come free."""
    trip = _find(db, trip_id)
    if trip["cancelled"] or not _is_late(app, trip) or _free(db, trip_id) <= free_before:
        return []
    waiting = _waiting(db, trip_id)
    for person in waiting:
        _tell(app, db, "place-available", trip_id, person["id"])
    return waiting


# Moving people

def _set_status(app, db, actor, trip_id, member_id, status, action):
    db.execute(
        "UPDATE signups SET status = ? WHERE trip_id = ? AND member_id = ?",
        (status, trip_id, member_id),
    )
    history.record(app, db, actor, action, member_id=member_id, trip_id=trip_id)


def _settle(app, db, actor, trip_id):
    """Make places and statuses agree. Returns ids (promoted, demoted)."""
    trip = _find(db, trip_id)
    going = [p for p in _signups(db, trip_id) if p["status"] == "going"]
    # Too many: the latest to sign up give up their places.
    demoted = [p["id"] for p in going[trip["places"]:]]
    for member_id in demoted:
        _set_status(app, db, actor, trip_id, member_id, "waiting", "moved-to-waiting-list")
        _forget_reminder(db, trip_id, member_id)
    promoted = []
    if not _is_late(app, trip):
        promoted = [p["id"] for p in _waiting(db, trip_id)[: _free(db, trip_id)]]
        for member_id in promoted:
            _set_status(app, db, actor, trip_id, member_id, "going", "promoted")
    return promoted, demoted


# Changes

def _require_open(app, trip, cancelled=False):
    """Nothing about a started trip can change; a cancelled one can only return."""
    if bool(trip["cancelled"]) != cancelled:
        raise Refused(409, "this trip is not cancelled" if cancelled
                      else "this trip has been cancelled")
    if trip["starts_at"] <= clock.stamp(app.clock.now()):
        raise Refused(409, "this trip has already started")


def _details(body):
    return {
        key: validation.text(body, key, limit, required=False, multiline=key in MULTILINE)
        for key, limit in DETAIL_LIMITS.items() if key in body
    }


def _note(body):
    """An organiser's optional message to go out with a change."""
    note = validation.text(body, "message", 1000, required=False, multiline=True)
    return f"From the organiser: {note}" if note else ""


def create(app, db, actor, body):
    values = {
        "title": validation.text(body, "title"),
        "starts_at": validation.future_time(body, "starts_at", app.clock.now()),
        "places": validation.places(body),
        **_details(body),
    }
    # Column names come from this module, never from the request.
    trip_id = db.execute(
        f"INSERT INTO trips ({', '.join(values)}) VALUES ({', '.join('?' * len(values))})",
        tuple(values.values()),
    ).lastrowid
    history.record(app, db, actor, "trip-created", trip_id=trip_id, **values)
    return trip_id


def change(app, db, actor, trip_id, body):
    trip = _find(db, trip_id)
    _require_open(app, trip)
    new = _details(body)
    if "title" in body:
        new["title"] = validation.text(body, "title")
    if "starts_at" in body:
        new["starts_at"] = validation.future_time(body, "starts_at", app.clock.now())
    if "places" in body:
        new["places"] = validation.places(body)
    if not new:
        raise Refused(400, "give something about the trip to change")
    note = _note(body)
    changed = {key: value for key, value in new.items() if value != trip[key]}

    before = _statuses(db, trip_id)
    free_before = _free(db, trip_id)
    if changed:
        db.execute(
            f"UPDATE trips SET {', '.join(f'{key} = ?' for key in changed)} WHERE id = ?",
            (*changed.values(), trip_id),
        )
        history.record(
            app, db, actor, "trip-changed", trip_id=trip_id,
            **{key: {"was": trip[key], "now": value} for key, value in changed.items()},
        )
    if "starts_at" in changed:
        _forget_reminder(db, trip_id)  # the new time gets its own reminder
    promoted, demoted = _settle(app, db, actor, trip_id)

    labels = {"starts_at": "Start", **dict(messages.DETAILS)}
    old = []
    for key in ANNOUNCED:
        if key in changed:
            was = app.messages.when(trip[key]) if key == "starts_at" else trip[key]
            old.append(f"{labels[key]} was: {was or '(not given)'}")
    announce = bool(old or note)
    news = [note, "\n".join(old)]
    for member_id in before:
        if member_id in promoted:
            _tell(app, db, "promoted", trip_id, member_id, *news)
        elif member_id in demoted:
            _tell(app, db, "demoted", trip_id, member_id, *news)
        elif announce:
            _tell(app, db, "trip-changed", trip_id, member_id, *news)
    _offer_free_places(app, db, trip_id, free_before)


def cancel(app, db, actor, trip_id, body):
    trip = _find(db, trip_id)
    _require_open(app, trip)
    note = _note(body)
    db.execute("UPDATE trips SET cancelled = 1 WHERE id = ?", (trip_id,))
    history.record(app, db, actor, "trip-cancelled", trip_id=trip_id, message=note)
    for person in _signups(db, trip_id):
        app.messages.send(db, "trip-cancelled", person, trip=trip, extra=[note])


def reinstate(app, db, actor, trip_id, body):
    """Bring back a cancelled trip with its sign-ups and waiting order."""
    trip = _find(db, trip_id)
    _require_open(app, trip, cancelled=True)
    note = _note(body)
    db.execute("UPDATE trips SET cancelled = 0 WHERE id = ?", (trip_id,))
    history.record(app, db, actor, "trip-reinstated", trip_id=trip_id, message=note)
    _forget_reminder(db, trip_id)
    # Someone may have left the club while it was cancelled.
    _settle(app, db, actor, trip_id)
    for person in _signups(db, trip_id):
        _tell(app, db, "trip-reinstated", trip_id, person["id"], note,
              "You have a place." if person["status"] == "going" else "")


def sign_up(app, db, actor, trip_id, member, restore=False):
    """Sign a member up. Signing up again changes nothing and sends nothing.

    restore=True gives someone who left their old position in the sign-up order.
    """
    trip = _find(db, trip_id)
    _require_open(app, trip)
    member_id = member["id"]
    if member_id in _statuses(db, trip_id):
        return _reply_status(db, trip_id, member_id)

    seq = _old_position(db, trip_id, member_id) if restore else None
    # A newcomer takes a free place only if nobody is already waiting for it.
    status = "going" if _free(db, trip_id) and not _waiting(db, trip_id) else "waiting"
    db.execute(
        "INSERT INTO signups (seq, trip_id, member_id, status) VALUES (?, ?, ?, ?)",
        (seq, trip_id, member_id, status),
    )
    history.record(app, db, actor, "joined", member_id=member_id, trip_id=trip_id, status=status)
    _tell(app, db, "booked" if status == "going" else "waiting", trip_id, member_id)
    if status == "going" and _is_late(app, trip):
        _tell_organisers(app, db, trip_id, actor, member_id, f"{member['name']} has joined.")
    return _reply_status(db, trip_id, member_id)


def _old_position(db, trip_id, member_id):
    row = db.execute(
        "SELECT json_extract(detail, '$.seq') FROM history"
        " WHERE action = 'left' AND trip_id = ? AND member_id = ? ORDER BY id DESC LIMIT 1",
        (trip_id, member_id),
    ).fetchone()
    if row is None:
        raise Refused(409, "there is no earlier sign-up to restore")
    return row[0]


def accept(app, db, actor, trip_id, member):
    """Take a free place from the waiting list. First come, first served."""
    trip = _find(db, trip_id)
    _require_open(app, trip)
    member_id = member["id"]
    status = _statuses(db, trip_id).get(member_id, (None, None))[0]
    if status is None:
        raise Refused(409, "not on the waiting list for this trip")
    if status == "waiting":
        if not _free(db, trip_id):
            raise Refused(409, "there is no free place; someone else may have accepted first")
        _set_status(app, db, actor, trip_id, member_id, "going", "accepted")
        _tell(app, db, "promoted", trip_id, member_id)
        _tell_organisers(app, db, trip_id, actor, member_id,
                         f"{member['name']} has accepted a free place.")
    return {"status": "going"}


def _leave(app, db, actor, trip_id, member):
    """Take someone off a trip, pass their place on and tell the organisers."""
    member_id = member["id"]
    leaving = next(p for p in _signups(db, trip_id) if p["id"] == member_id)
    free_before = _free(db, trip_id)
    db.execute("DELETE FROM signups WHERE trip_id = ? AND member_id = ?", (trip_id, member_id))
    _forget_reminder(db, trip_id, member_id)
    history.record(app, db, actor, "left", member_id=member_id, trip_id=trip_id,
                   status=leaving["status"], seq=leaving["seq"])
    promoted, _ = _settle(app, db, actor, trip_id)
    for other in promoted:
        _tell(app, db, "promoted", trip_id, other)
    offered = _offer_free_places(app, db, trip_id, free_before)
    if leaving["status"] != "going":
        return
    if promoted:
        names = ", ".join(_member(db, other)["name"] for other in promoted)
        outcome = f"The place has gone to {names}."
    elif offered:
        outcome = (f"The place is free. The {len(offered)} waiting have been told, and the "
                   "first to accept gets it.")
    else:
        outcome = "Nobody has taken the place."
    _tell_organisers(app, db, trip_id, actor, member_id,
                     f"{member['name']} has dropped out. {outcome}")


def drop_out(app, db, actor, trip_id, member):
    trip = _find(db, trip_id)
    _require_open(app, trip)
    if member["id"] not in _statuses(db, trip_id):
        raise Refused(409, "not signed up for this trip")
    _leave(app, db, actor, trip_id, member)
    app.messages.send(db, "dropout", member, trip=trip)


def withdraw_from_upcoming(app, db, actor, member):
    """Take a departing member off every trip that hasn't started.

    Returns the titles of those that were still going ahead.
    """
    rows = db.execute(
        "SELECT trips.* FROM signups JOIN trips ON trips.id = trip_id"
        " WHERE member_id = ? AND starts_at > ? ORDER BY starts_at",
        (member["id"], clock.stamp(app.clock.now())),
    ).fetchall()
    for trip in rows:
        if trip["cancelled"]:
            db.execute(
                "DELETE FROM signups WHERE trip_id = ? AND member_id = ?",
                (trip["id"], member["id"]),
            )
        else:
            _leave(app, db, actor, trip["id"], member)
    return [trip["title"] for trip in rows if not trip["cancelled"]]


# Timed work

def _trips_due_a_reminder(app, db):
    now = app.clock.now()
    soon = now + timedelta(days=app.config.reminder_days + 2)
    rows = db.execute(
        "SELECT * FROM trips WHERE cancelled = 0 AND starts_at > ? AND starts_at <= ?",
        (clock.stamp(now), clock.stamp(soon)),
    ).fetchall()
    return [trip for trip in rows if _reminder_due(app, trip)]


def send_due_reminders(app, db):
    for trip in _trips_due_a_reminder(app, db):
        for person in _signups(db, trip["id"]):
            if person["status"] == "going" and _mark_reminded(db, trip["id"], person["id"]):
                app.messages.send(db, "reminder", person, trip=trip, reminder=True)


def mark_due_reminders_sent(app, db):
    """After a restore: assume reminders already due went out before the loss."""
    for trip in _trips_due_a_reminder(app, db):
        for person in _signups(db, trip["id"]):
            if person["status"] == "going":
                _mark_reminded(db, trip["id"], person["id"])
