"""Trips: setting them up, changing, cancelling and showing them."""

from . import audit, bookings, members, notify
from .clock import in_words, iso, parse_time
from .errors import Refused
from .fields import text, whole_number

_TITLE = "Please give the trip a short title."
_PLACES = "Please give the number of places as a whole number above zero."


def get(app, trip_id):
    trip = app.store.one("SELECT * FROM trips WHERE id = ?", trip_id)
    if trip is None:
        raise Refused(404, "There is no trip like that.")
    return trip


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
    trip_id = app.store.run(
        "INSERT INTO trips (title, starts_at, places) VALUES (?, ?, ?)", title, starts_at, places
    )
    _set_contacts(app, trip_id, body.get("contacts", [actor["id"]]))
    audit.record(app, now, actor, "created trip", trip_id=trip_id)
    return {"id": trip_id}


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
    if "contacts" in body:
        _set_contacts(app, trip["id"], body["contacts"])
    app.store.run(
        "UPDATE trips SET title = ?, starts_at = ?, places = ? WHERE id = ?",
        title, starts_at, places, trip["id"],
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


# ---- showing trips ----------------------------------------------------------

def _summary(app, viewer, trip):
    shown = {
        "id": trip["id"],
        "title": trip["title"],
        "starts_at": iso(trip["starts_at"], app.config.zone),
        "places": trip["places"],
        "places_taken": bookings.places_taken(app, trip["id"]),
        "cancelled": bool(trip["cancelled"]),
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
