"""Trips, signing up, and the waiting list.

Each signup either has a place (`going`) or is waiting, in the order joined.
The rules, all in this file:

* Until the late window (the last 24 hours, by default) a free place goes to the
  first person waiting.
* Inside the late window nothing is handed out: everyone waiting is emailed and
  the first to accept gets the place.
* Cutting the number of places removes nobody. An over-full trip takes no
  sign-ups until enough people have dropped out or been taken off.
"""
from . import clock, mail, reminders, validate
from .errors import Refused

DETAILS = tuple(mail.DETAIL_LABELS)
_LONG = {"what_to_bring": 1000, "description": 2000}


def _find(ctx, trip_id):
    trip = ctx.db.execute("SELECT * FROM trips WHERE id = ?", (trip_id,)).fetchone()
    if not trip:
        raise Refused(404, "No such trip")
    return trip


def _find_open(ctx, trip_id):
    """A trip that can still be changed."""
    trip = _find(ctx, trip_id)
    if trip["cancelled"]:
        raise Refused(409, "This trip has been cancelled")
    if trip["starts_at"] <= ctx.now:
        raise Refused(409, "This trip has already started")
    return trip


def signed_up(ctx, trip_id):
    """(going, waiting): member rows, each in the order they signed up."""
    rows = ctx.db.execute(
        "SELECT members.*, signups.going FROM signups "
        "JOIN members ON members.id = signups.member_id WHERE trip_id = ? ORDER BY seq",
        (trip_id,),
    ).fetchall()
    return [r for r in rows if r["going"]], [r for r in rows if not r["going"]]


def _free(trip, going):
    """Places going spare. Negative when the trip is over-full."""
    return trip["places"] - len(going)


def _is_late(ctx, trip):
    return trip["starts_at"] - ctx.now <= ctx.settings.late_window_hours * 3600


def _standing(ctx, trip_id, member_id):
    """(status, position in the waiting list) for one member."""
    going, waiting = signed_up(ctx, trip_id)
    if any(person["id"] == member_id for person in going):
        return "going", None
    for position, person in enumerate(waiting, start=1):
        if person["id"] == member_id:
            return "waiting", position
    return None, None


def _status_reply(status, position):
    return {"status": status} if position is None else {"status": status, "position": position}


def contact_line(person):
    return f"{person['name']}, {person['phone'] or 'no phone number'}, {person['email']}"


def _tell_organisers_if_late(ctx, trip, *news):
    if not _is_late(ctx, trip):
        return
    going, waiting = signed_up(ctx, trip["id"])
    totals = f"Now going: {len(going)} of {trip['places']}. Waiting: {len(waiting)}."
    for organiser in ctx.organisers():
        mail.about_trip(ctx, organiser, "late_change", trip, *news, totals)


def _give_place(ctx, trip, person, action):
    ctx.db.execute(
        "UPDATE signups SET going = 1 WHERE trip_id = ? AND member_id = ?",
        (trip["id"], person["id"]),
    )
    ctx.record(action, trip_id=trip["id"], member_id=person["id"])
    mail.about_trip(ctx, person, "promoted", trip)
    reminders.covered_if_due(ctx, trip, person["id"])


def _offer_fact(ctx):
    return f"To accept, log in at {ctx.settings.login_url} and accept the place on this trip."


def _fill(ctx, trip, free_before):
    """Deal with free places after a change. `free_before` is what was free before it."""
    going, waiting = signed_up(ctx, trip["id"])
    free = _free(trip, going)
    if free <= 0 or not waiting or trip["cancelled"]:
        return
    if not _is_late(ctx, trip):
        for person in waiting[:free]:
            _give_place(ctx, trip, person, "moved up from waiting list")
    elif free > max(free_before, 0):
        ctx.record("free place offered to waiting list", trip_id=trip["id"])
        for person in waiting:
            mail.about_trip(ctx, person, "offer", trip, _offer_fact(ctx))


# --- Reading ---


def _view(ctx, trip):
    going, waiting = signed_up(ctx, trip["id"])
    status, position = _standing(ctx, trip["id"], ctx.actor_id)
    you = _status_reply(status, position) if status else None
    if status == "waiting":
        open_now = not trip["cancelled"] and trip["starts_at"] > ctx.now
        you["can_accept"] = open_now and _free(trip, going) > 0
    return {
        "id": trip["id"],
        "title": trip["title"],
        "starts_at": clock.to_iso(trip["starts_at"]),
        "places": trip["places"],
        "places_taken": len(going),
        "cancelled": bool(trip["cancelled"]),
        **{name: trip[name] for name in DETAILS},
        "you": you,
    }


def listing(ctx, query):
    """Upcoming trips soonest first, or with ?when=past, past ones latest first.
    Cancelled trips appear in both, marked."""
    when = query.get("when", "upcoming")
    if when == "upcoming":
        sql = "SELECT * FROM trips WHERE starts_at > ? ORDER BY starts_at, id"
    elif when == "past":
        sql = "SELECT * FROM trips WHERE starts_at <= ? ORDER BY starts_at DESC, id DESC"
    else:
        raise Refused(400, "'when' must be 'upcoming' or 'past'")
    return {"trips": [_view(ctx, trip) for trip in ctx.db.execute(sql, (ctx.now,)).fetchall()]}


def detail(ctx, trip_id):
    trip = _find(ctx, trip_id)
    view = _view(ctx, trip)
    if ctx.actor["organiser"]:
        for key, people in zip(("going", "waiting"), signed_up(ctx, trip_id)):
            view[key] = [
                {"member_id": p["id"], "name": p["name"], "phone": p["phone"], "email": p["email"]}
                for p in people
            ]
    return view


# --- Organising ---


def _detail_value(body, name):
    return validate.text(body, name, max_length=_LONG.get(name, 200), required=False,
                         multiline=name in _LONG)


def create(ctx, body):
    values = {
        "title": validate.text(body, "title"),
        "starts_at": validate.future_time(body, "starts_at", ctx.now),
        "places": validate.places(body),
        **{name: _detail_value(body, name) for name in DETAILS},
    }
    cursor = ctx.db.execute(
        f"INSERT INTO trips ({', '.join(values)}) VALUES ({', '.join('?' * len(values))})",
        tuple(values.values()),
    )
    ctx.record("trip created", trip_id=cursor.lastrowid, detail=values["title"])
    return {"id": cursor.lastrowid}


def _describe_changes(ctx, old, new):
    """What members are told about, in words."""
    lines = []
    if new["title"] != old["title"]:
        lines.append(f"The trip \"{old['title']}\" is now called \"{new['title']}\".")
    if new["starts_at"] != old["starts_at"]:
        zone = ctx.settings.zone
        lines.append(f"The start has moved from {clock.to_words(old['starts_at'], zone)} "
                     f"to {clock.to_words(new['starts_at'], zone)}.")
    for name, label in mail.DETAIL_LABELS.items():
        if new[name] != old[name]:
            was = f" (it was: {old[name]})" if old[name] else ""
            lines.append(f"{label} is now: {new[name] or 'not given'}{was}")
    return lines


def update(ctx, trip_id, body):
    old = _find_open(ctx, trip_id)
    validate.only(body, {"title", "starts_at", "places", "message", *DETAILS})
    new = dict(old)
    if "title" in body:
        new["title"] = validate.text(body, "title")
    if "starts_at" in body:
        new["starts_at"] = validate.future_time(body, "starts_at", ctx.now)
    if "places" in body:
        new["places"] = validate.places(body)
    for name in DETAILS:
        if name in body:
            new[name] = _detail_value(body, name)
    note = validate.message(body)

    free_before = _free(old, signed_up(ctx, trip_id)[0])
    changed = [name for name in ("title", "starts_at", "places", *DETAILS) if new[name] != old[name]]
    if changed:
        ctx.db.execute(
            f"UPDATE trips SET {', '.join(f'{name} = ?' for name in changed)} WHERE id = ?",
            (*[new[name] for name in changed], trip_id),
        )
        ctx.record("trip changed", trip_id=trip_id, detail="; ".join(
            f"{name}: {old[name]!r} -> {new[name]!r}" for name in changed))
    _fill(ctx, new, free_before)

    news = _describe_changes(ctx, old, new)
    if note:
        news.append(note)
    if news:
        going, waiting = signed_up(ctx, trip_id)
        for person in going:
            mail.about_trip(ctx, person, "changed", new, *news, "You have a place.")
        for position, person in enumerate(waiting, start=1):
            mail.about_trip(ctx, person, "changed", new, *news,
                            f"You are number {position} on the waiting list.")
        if new["starts_at"] != old["starts_at"]:
            for person in going + waiting:
                reminders.covered_if_due(ctx, new, person["id"])
    return {}


def cancel(ctx, trip_id, body):
    trip = _find_open(ctx, trip_id)
    note = validate.message(body)
    ctx.db.execute("UPDATE trips SET cancelled = 1 WHERE id = ?", (trip_id,))
    ctx.record("trip cancelled", trip_id=trip_id, detail=note)
    going, waiting = signed_up(ctx, trip_id)
    for person in going + waiting:
        mail.about_trip(ctx, person, "cancelled", trip, note)
    return {}


def send_message(ctx, trip_id, body):
    """An organiser writes to everyone signed up."""
    trip = _find(ctx, trip_id)
    note = validate.message(body, required=True)
    ctx.record("message sent", trip_id=trip_id, detail=note)
    going, waiting = signed_up(ctx, trip_id)
    for person in going + waiting:
        mail.about_trip(ctx, person, "message", trip, note)
    return {"sent": len(going) + len(waiting)}


# --- Joining and leaving ---


def _join(ctx, trip, member, by_organiser):
    """Put a member on a trip. Joining twice changes nothing, except that an
    organiser adding someone who is waiting gives them any free place."""
    trip_id = trip["id"]
    going, waiting = signed_up(ctx, trip_id)
    free = _free(trip, going)
    status, position = _standing(ctx, trip_id, member["id"])
    note = "An organiser added you." if by_organiser else ""

    if status == "waiting" and by_organiser and free > 0:
        _give_place(ctx, trip, member, "given a place by organiser")
        _tell_organisers_if_late(ctx, trip, f"Given a place: {contact_line(member)}")
    elif status is None:
        if free < 0:
            raise Refused(409, "This trip has more people than places, so it is not "
                               "taking sign-ups")
        # A free place with people waiting is theirs to accept, not a newcomer's.
        gets_place = free > 0 and (by_organiser or not waiting)
        ctx.db.execute(
            "INSERT INTO signups (trip_id, member_id, going) VALUES (?, ?, ?)",
            (trip_id, member["id"], gets_place),
        )
        ctx.record("added by organiser" if by_organiser else "signed up", trip_id=trip_id,
                   member_id=member["id"], detail="going" if gets_place else "waiting")
        if gets_place:
            mail.about_trip(ctx, member, "signed_up", trip, note)
            _tell_organisers_if_late(ctx, trip, f"Joined: {contact_line(member)}")
        else:
            position = len(waiting) + 1
            if free > 0:
                after = f"A place is free now. {_offer_fact(ctx)}"
            elif _is_late(ctx, trip):
                after = "If a place comes free we will email you so that you can accept it."
            else:
                after = "If a place comes free we will email you."
            mail.about_trip(ctx, member, "waiting", trip, note,
                            f"You are number {position} on the list. {after}")
        reminders.covered_if_due(ctx, trip, member["id"])
    return _status_reply(*_standing(ctx, trip_id, member["id"]))


def sign_up(ctx, trip_id):
    return _join(ctx, _find_open(ctx, trip_id), ctx.actor, by_organiser=False)


def _member(ctx, member_id):
    member = ctx.db.execute(
        "SELECT * FROM members WHERE id = ? AND removed = 0", (member_id,)
    ).fetchone()
    if not member:
        raise Refused(404, "No such member")
    return member


def add_member(ctx, trip_id, member_id):
    trip = _find_open(ctx, trip_id)
    return _join(ctx, trip, _member(ctx, member_id), by_organiser=True)


def accept(ctx, trip_id):
    """Take a free place from the waiting list. First come, first served."""
    trip = _find_open(ctx, trip_id)
    status, _ = _standing(ctx, trip_id, ctx.actor_id)
    if status is None:
        raise Refused(409, "You are not on the waiting list for this trip")
    if status == "waiting":
        if _free(trip, signed_up(ctx, trip_id)[0]) <= 0:
            raise Refused(409, "Sorry, there is no free place. You are still on the waiting list")
        _give_place(ctx, trip, ctx.actor, "accepted a place")
        _tell_organisers_if_late(ctx, trip, f"Accepted a place: {contact_line(ctx.actor)}")
    return {"status": "going"}


def _leave(ctx, trip, member, action):
    going, _ = signed_up(ctx, trip["id"])
    was_going = any(person["id"] == member["id"] for person in going)
    ctx.db.execute(
        "DELETE FROM signups WHERE trip_id = ? AND member_id = ?", (trip["id"], member["id"])
    )
    ctx.record(action, trip_id=trip["id"], member_id=member["id"],
               detail="had a place" if was_going else "was waiting")
    _fill(ctx, trip, _free(trip, going))
    if was_going and not trip["cancelled"]:
        after_going, waiting = signed_up(ctx, trip["id"])
        news = [f"Left: {contact_line(member)}"]
        if waiting and _free(trip, after_going) > 0:
            news.append("Everyone waiting has been asked to accept the free place.")
        _tell_organisers_if_late(ctx, trip, *news)


def _require_signed_up(ctx, trip_id, member_id, message):
    if _standing(ctx, trip_id, member_id)[0] is None:
        raise Refused(409, message)


def drop_out(ctx, trip_id):
    trip = _find_open(ctx, trip_id)
    _require_signed_up(ctx, trip_id, ctx.actor_id, "You are not signed up for this trip")
    _leave(ctx, trip, ctx.actor, "dropped out")
    mail.about_trip(ctx, ctx.actor, "dropped_out", trip)
    return {}


def take_off(ctx, trip_id, member_id):
    trip = _find_open(ctx, trip_id)
    member = _member(ctx, member_id)
    _require_signed_up(ctx, trip_id, member_id, "That member is not signed up for this trip")
    _leave(ctx, trip, member, "taken off by organiser")
    mail.about_trip(ctx, member, "taken_off", trip)
    return {}


def withdraw_everywhere(ctx, member):
    """Take a member off every trip that has not started yet."""
    upcoming = ctx.db.execute(
        "SELECT trips.* FROM trips JOIN signups ON signups.trip_id = trips.id "
        "WHERE member_id = ? AND starts_at > ?",
        (member["id"], ctx.now),
    ).fetchall()
    for trip in upcoming:
        _leave(ctx, trip, member, "taken off: membership ended")
