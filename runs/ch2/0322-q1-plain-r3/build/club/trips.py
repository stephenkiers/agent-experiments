"""Trips: setting them up, changing, cancelling and showing them."""

from . import audit, bookings, members, notify
from .clock import in_words, iso, parse_time
from .errors import Refused
from .fields import optional_text, text, whole_number

_TITLE = "Please give the trip a short title."
_MEETING = "Please give the meeting point as one line of text of at most 200 characters."
_LIMIT = "Please give the waiting list limit as a whole number, or leave it empty for no limit."
_PLACES = "Please give the number of places as a whole number above zero."


def get(app, trip_id):
    trip = app.store.one("SELECT * FROM trips WHERE id = ?", trip_id)
    if trip is None:
        raise Refused(404, "There is no trip like that.")
    return trip


def _limit(value):
    return None if value is None else whole_number(value, _LIMIT, low=0)


def _start_time(app, now, value):
    try:
        starts_at = parse_time(value, app.config.zone)
    except (ValueError, OverflowError):
        raise Refused(400, "Please give the date and time that the trip starts.")
    if starts_at <= now:
        raise Refused(400, "The trip must start at a time in the future.")
    return starts_at


def _set_contacts(app, trip_id, ids):
    if not isinstance(ids, list):
        raise Refused(400, "Please give the contacts as a list of organisers.")
    chosen = []
    for member_id in ids:
        if not members.get_active(app, member_id)["organiser"]:
            raise Refused(400, "Only organisers can be contacts for a trip.")
        chosen.append(member_id)
    app.store.run("DELETE FROM contacts WHERE trip_id = ?", trip_id)
    for member_id in set(chosen):
        app.store.run("INSERT INTO contacts VALUES (?, ?)", trip_id, member_id)


def create(app, now, actor, body):
    title = text(body.get("title"), _TITLE)
    starts_at = _start_time(app, now, body.get("starts_at"))
    places = whole_number(body.get("places"), _PLACES, low=1)
    meeting_point = optional_text(body.get("meeting_point", ""), _MEETING)
    reserve_limit = _limit(body.get("reserve_limit"))
    trip_id = app.store.run(
        "INSERT INTO trips (title, starts_at, places, meeting_point, reserve_limit)"
        " VALUES (?, ?, ?, ?, ?)",
        title, starts_at, places, meeting_point, reserve_limit,
    )
    _set_contacts(app, trip_id, body.get("contacts", [actor["id"]]))
    audit.record(app, now, actor, "created trip", trip_id=trip_id)
    return {"id": trip_id}


def copy(app, now, actor, trip, body):
    """A new trip like `trip`, at a new time: nobody booked, never cancelled."""
    if body.get("starts_at") is None:
        raise Refused(400, "Please give the date and time that the new trip starts.")
    starts_at = _start_time(app, now, body["starts_at"])
    new_id = app.store.run(
        "INSERT INTO trips (title, starts_at, places, meeting_point, reserve_limit)"
        " VALUES (?, ?, ?, ?, ?)",
        trip["title"], starts_at, trip["places"], trip["meeting_point"], trip["reserve_limit"],
    )
    # Contacts who have since left, or are no longer organisers, are not carried over.
    _set_contacts(app, new_id, [c["id"] for c in notify.contact_people(app, trip["id"])])
    audit.record(app, now, actor, "copied trip", trip_id=new_id)
    return {"id": new_id}


def change(app, now, actor, trip, body):
    if trip["cancelled"]:
        raise Refused(409, "This trip has been cancelled, so it cannot be changed.")
    title, starts_at, places = trip["title"], trip["starts_at"], trip["places"]
    if "title" in body:
        title = text(body["title"], _TITLE)
    if now >= trip["starts_at"] and ("starts_at" in body or "places" in body):
        raise Refused(409, "This trip has started, so its time and places are fixed.")
    if "starts_at" in body:
        starts_at = _start_time(app, now, body["starts_at"])
    if "places" in body:
        places = whole_number(body["places"], _PLACES, low=0)
    meeting_point = trip["meeting_point"]
    if "meeting_point" in body:
        meeting_point = optional_text(body["meeting_point"], _MEETING)
    reserve_limit = trip["reserve_limit"]
    if "reserve_limit" in body:
        reserve_limit = _limit(body["reserve_limit"])
    if "contacts" in body:
        _set_contacts(app, trip["id"], body["contacts"])
    app.store.run(
        "UPDATE trips SET title = ?, starts_at = ?, places = ?, meeting_point = ?,"
        " reserve_limit = ? WHERE id = ?",
        title, starts_at, places, meeting_point, reserve_limit, trip["id"],
    )
    audit.record(app, now, actor, "changed trip", trip_id=trip["id"])

    changed = get(app, trip["id"])
    if starts_at != trip["starts_at"]:
        app.store.run("UPDATE bookings SET lapsed = 0 WHERE trip_id = ?", trip["id"])
    if (title, starts_at) != (trip["title"], trip["starts_at"]) and now < trip["starts_at"]:
        for booking in bookings.for_trip(app, trip["id"]):
            member = app.store.one("SELECT * FROM members WHERE id = ?", booking["member_id"])
            notify.tell_about_trip(
                app, "trip_changed", member, changed, now,
                old_trip=trip["title"], old_when=in_words(trip["starts_at"], app.config.zone),
            )
    bookings.settle(app, changed, now)


def cancel(app, now, actor, trip):
    if trip["cancelled"]:
        return
    if now >= trip["starts_at"]:
        raise Refused(409, "This trip has started, so it cannot be cancelled.")
    app.store.run("UPDATE trips SET cancelled = 1 WHERE id = ?", trip["id"])
    audit.record(app, now, actor, "cancelled trip", trip_id=trip["id"])
    for booking in bookings.for_trip(app, trip["id"]):
        member = app.store.one("SELECT * FROM members WHERE id = ?", booking["member_id"])
        notify.tell_about_trip(app, "trip_cancelled", member, trip, now)
    bookings.settle(app, get(app, trip["id"]), now)


def reopen(app, now, actor, trip):
    """Put a cancelled trip back on. Bookings were kept, so everyone is booked as before."""
    if not trip["cancelled"]:
        return
    if now >= trip["starts_at"]:
        raise Refused(409, "This trip has already started, so it cannot be put back on.")
    app.store.run("UPDATE trips SET cancelled = 0 WHERE id = ?", trip["id"])
    audit.record(app, now, actor, "reopened trip", trip_id=trip["id"])
    reopened = get(app, trip["id"])
    for booking in bookings.for_trip(app, trip["id"]):
        member = app.store.one("SELECT * FROM members WHERE id = ?", booking["member_id"])
        if not member["active"]:
            # Removed while the trip was cancelled: their place is passed on, as on any trip.
            app.store.run("DELETE FROM bookings WHERE id = ?", booking["id"])
            continue
        notify.tell_about_trip(app, "reopened", member, reopened, now)
    bookings.settle(app, reopened, now)


# ---- showing trips ----------------------------------------------------------

def _summary(app, viewer, trip):
    shown = {
        "id": trip["id"],
        "title": trip["title"],
        "starts_at": iso(trip["starts_at"], app.config.zone),
        "places": trip["places"],
        "meeting_point": trip["meeting_point"],
        "places_taken": bookings.places_taken(app, trip["id"]),
        "cancelled": bool(trip["cancelled"]),
        "reserve_limit": trip["reserve_limit"],
    }
    if viewer["organiser"]:
        shown["contacts"] = [c["id"] for c in notify.contact_people(app, trip["id"])]
    return shown


def listing(app, now, viewer, include_past):
    """Soonest first. Trips that have started are left out unless asked for."""
    rows = app.store.all(
        "SELECT * FROM trips WHERE ? OR starts_at > ? ORDER BY starts_at, id", include_past, now
    )
    return {"trips": [_summary(app, viewer, trip) for trip in rows]}


def mine(app, now, viewer):
    """Upcoming, uncancelled trips the viewer has a booking on, soonest first."""
    rows = app.store.all(
        "SELECT t.* FROM trips t JOIN bookings b ON b.trip_id = t.id"
        " WHERE b.member_id = ? AND t.starts_at > ? AND NOT t.cancelled"
        " ORDER BY t.starts_at, t.id",
        viewer["id"], now,
    )
    result = []
    for trip in rows:
        state = bookings.state_of(app, trip["id"], viewer["id"])
        entry = {"id": trip["id"], "title": trip["title"],
                 "starts_at": iso(trip["starts_at"], app.config.zone),
                 "meeting_point": trip["meeting_point"], "status": state["status"]}
        if state["status"] != "going":
            entry["position"] = state["position"]
        result.append(entry)
    return {"trips": result}


def stats(app, now):
    """A few numbers for the committee. Only trips not started and not cancelled count."""
    upcoming = app.store.all("SELECT * FROM trips WHERE starts_at > ? AND NOT cancelled", now)
    waiting = 0
    for trip in upcoming:
        waiting += len(bookings.waiting(app, trip["id"]))
    return {
        "members": app.store.one("SELECT COUNT(*) AS n FROM members WHERE active")["n"],
        "upcoming_trips": len(upcoming),
        "places": sum(t["places"] for t in upcoming),
        "places_taken": sum(bookings.places_taken(app, t["id"]) for t in upcoming),
        "waiting": waiting,
    }


def short_name(name):
    """"Mary Ann Oliver" becomes "Mary O."; a single word is left alone."""
    words = name.split()
    return f"{words[0]} {words[-1][0]}." if len(words) > 1 else name


def detail(app, viewer, trip):
    shown = _summary(app, viewer, trip)
    shown["me"] = bookings.state_of(app, trip["id"], viewer["id"])
    people = app.store.all(
        "SELECT b.going, b.guests, m.id, m.name, m.phone FROM bookings b"
        " JOIN members m ON m.id = b.member_id WHERE b.trip_id = ? ORDER BY b.id",
        trip["id"],
    )
    if viewer["organiser"]:
        def entry(row):
            result = {"member_id": row["id"], "name": row["name"], "phone": row["phone"]}
            names = bookings.guests(row)
            if names:
                result["guest_name"] = ", ".join(names)
            return result

        shown["going"] = [entry(p) for p in people if p["going"]]
        shown["waiting"] = [entry(p) for p in people if not p["going"]]
    elif shown["me"]["status"] == "going":
        shown["going"] = [{"name": short_name(p["name"])} for p in people if p["going"]]
    return shown
