"""Trips. Functions expect to run inside a database transaction."""
from . import bookings, members
from .clock import parse_iso, spoken, to_iso
from .errors import bad_request, not_found


def get(app, trip_id):
    trip = app.db.one("SELECT * FROM trips WHERE id = ?", trip_id)
    if not trip:
        raise not_found("trip")
    return trip


def wording(app, trip):
    return {"trip_title": trip["title"], "trip_time": spoken(trip["starts_at"], app.config.zone)}


def contacts(app, trip_id):
    return app.db.all(
        "SELECT m.* FROM contacts c JOIN members m ON m.id = c.member_id"
        " WHERE c.trip_id = ? AND m.active AND m.organiser ORDER BY m.id", trip_id)


def reply_to(app, trip_id):
    return [c["email"] for c in contacts(app, trip_id)] or [members.club_contact(app)]


def _clean_start(app, value):
    try:
        starts_at = parse_iso(value)
    except (AttributeError, TypeError, ValueError, OverflowError):
        raise bad_request("'starts_at' must be a time such as 2027-05-01T08:00:00Z.") from None
    # Kept well inside what dates can represent, whatever the time zone and reminder settings.
    if not parse_iso("2000-01-01T00:00:00Z") < starts_at < parse_iso("9000-01-01T00:00:00Z"):
        raise bad_request("That date is out of range.")
    if starts_at <= app.clock.now():
        raise bad_request("A trip cannot start in the past.", "time_in_past")
    return starts_at


def _clean_places(value):
    if type(value) is not int or not 1 <= value <= 100000:
        raise bad_request("'places' must be a whole number, at least 1.")
    return value


def create(app, actor, data):
    title = members.clean_text(data.get("title"), "title")
    starts_at = _clean_start(app, data.get("starts_at"))
    places = _clean_places(data.get("places"))
    trip_id = app.db.run("INSERT INTO trips (title, starts_at, places) VALUES (?, ?, ?)",
                         title, starts_at, places).lastrowid
    app.db.run("INSERT INTO contacts VALUES (?, ?)", trip_id, actor["id"])
    app.record(actor, "trip_created", trip_id=trip_id)
    return trip_id


def _set_contacts(app, trip_id, ids):
    if not isinstance(ids, list):
        raise bad_request("'contacts' must be a list of organisers' member numbers.")
    for member_id in ids:
        member = members.get(app, member_id)
        if not member["active"] or not member["organiser"]:
            raise bad_request("Only organisers can be contacts for a trip.", "not_an_organiser")
    before = [c["id"] for c in contacts(app, trip_id)]
    app.db.run("DELETE FROM contacts WHERE trip_id = ?", trip_id)
    for member_id in set(ids):
        app.db.run("INSERT INTO contacts VALUES (?, ?)", trip_id, member_id)
    return sorted(set(ids)) != before


def change(app, actor, trip_id, data):
    bookings.settle(app, trip_id)
    old = get(app, trip_id)
    bookings.require_open(app, old)
    title = members.clean_text(data["title"], "title") if "title" in data else old["title"]
    places = _clean_places(data["places"]) if "places" in data else old["places"]
    starts_at = old["starts_at"]
    # Sending back the current time unchanged is fine.
    if "starts_at" in data and data["starts_at"] != to_iso(starts_at):
        starts_at = _clean_start(app, data["starts_at"])
    changed = "contacts" in data and _set_contacts(app, trip_id, data["contacts"])
    moved = starts_at != old["starts_at"]
    if not (changed or moved or title != old["title"] or places != old["places"]):
        return
    app.db.run("UPDATE trips SET title = ?, starts_at = ?, places = ? WHERE id = ?",
               title, starts_at, places, trip_id)
    app.record(actor, "trip_changed", trip_id=trip_id)
    if moved:
        app.db.run("DELETE FROM reminders WHERE trip_id = ?", trip_id)  # remind again for the new time
        trip = get(app, trip_id)
        for row in app.db.all("SELECT member_id FROM signups WHERE trip_id = ? ORDER BY id", trip_id):
            bookings.tell(app, "time_changed", trip, row["member_id"],
                          old_time=spoken(old["starts_at"], app.config.zone))
    bookings.settle(app, trip_id)


def cancel(app, actor, trip_id):
    trip = get(app, trip_id)
    if trip["cancelled"]:
        return
    bookings.require_open(app, trip)
    app.db.run("UPDATE trips SET cancelled = 1 WHERE id = ?", trip_id)
    app.record(actor, "trip_cancelled", trip_id=trip_id)
    for row in app.db.all("SELECT member_id FROM signups WHERE trip_id = ? ORDER BY id", trip_id):
        bookings.tell(app, "cancelled", trip, row["member_id"])


def view(app, trip, viewer):
    """A trip as `viewer` may see it."""
    me = bookings.standing(app, trip["id"], viewer["id"])
    if (me["status"] == "waiting" and not trip["cancelled"] and not bookings.started(app, trip)
            and bookings.in_late_window(app, trip) and bookings.free_places(app, trip)):
        me = {"status": "offered"}
    signup = bookings.find(app, trip["id"], viewer["id"])
    return {
        "id": trip["id"], "title": trip["title"], "starts_at": to_iso(trip["starts_at"]),
        "places": trip["places"], "places_taken": bookings.places_taken(app, trip["id"]),
        "cancelled": bool(trip["cancelled"]),
        "contacts": [c["id"] for c in contacts(app, trip["id"])],
        "me": me, "my_guest_name": signup["guest_name"] if signup else None,
    }


def detail(app, trip_id, viewer):
    trip = get(app, trip_id)
    result = view(app, trip, viewer)
    if viewer["organiser"]:
        for status in ("going", "waiting"):
            result[status] = [{"member_id": s["member_id"], "name": s["name"], "phone": s["phone"],
                               "guest_name": s["guest_name"]}
                              for s in bookings.signups(app, trip_id, status)]
    elif result["me"]["status"] == "going":
        result["going"] = []
        for s in bookings.signups(app, trip_id, "going"):
            name = members.short_name(s["name"])
            result["going"].append({"name": name})
            if s["guest_name"]:
                result["going"].append({"name": f"{name} + guest"})
    return result


def listing(app, viewer, include_past):
    rows = app.db.all("SELECT * FROM trips WHERE ? OR starts_at > ? ORDER BY starts_at, id",
                      include_past, app.clock.now())
    return [view(app, trip, viewer) for trip in rows]


def upcoming_ids(app):
    return [r["id"] for r in app.db.all(
        "SELECT id FROM trips WHERE NOT cancelled AND starts_at > ? ORDER BY starts_at, id", app.clock.now())]
