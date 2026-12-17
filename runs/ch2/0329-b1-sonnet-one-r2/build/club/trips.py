"""Trips: creating, changing, cancelling and showing them."""
from . import bookings, clock, members, notify, validate
from .errors import Refused, invalid


def get(app, trip_id):
    row = app.db.one("SELECT * FROM trips WHERE id = ?", trip_id)
    if row is None:
        raise Refused("not_found", "There is no such trip.")
    return row


def _future_time(app, value):
    try:
        moment = clock.parse(value)
    except (ValueError, OverflowError):
        raise invalid("starts_at must be a time like 2027-05-01T08:00:00Z.") from None
    if moment <= app.clock.now():
        raise invalid("The trip must start in the future.")
    return clock.text(moment)


def create(app, actor, data):
    title = validate.line(data.get("title"), "title")
    starts_at = _future_time(app, data.get("starts_at"))
    places = validate.whole_number(data.get("places"), "places")
    trip_id = app.db.run("INSERT INTO trips (title, starts_at, places) VALUES (?, ?, ?)",
                         title, starts_at, places).lastrowid
    app.db.run("INSERT INTO contacts (trip_id, member_id) VALUES (?, ?)", trip_id, actor["id"])
    app.record(actor, "trip_created", trip_id=trip_id)
    return trip_id


def _organiser_ids(app, value):
    if not isinstance(value, list) or any(type(item) is not int for item in value):
        raise invalid("contacts must be a list of organisers' ids.")
    allowed = {r["id"] for r in app.db.all(
        "SELECT id FROM members WHERE organiser = 1 AND active = 1")}
    if not set(value) <= allowed:
        raise invalid("Only organisers can be trip contacts.")
    return sorted(set(value))


def change(app, actor, trip_id, data):
    trip = get(app, trip_id)
    bookings.require_open(app, trip)
    title, starts_at, places = trip["title"], trip["starts_at"], trip["places"]
    if "title" in data:
        title = validate.line(data["title"], "title")
    if "starts_at" in data:
        try:
            unchanged = clock.text(clock.parse(data["starts_at"])) == starts_at
        except (ValueError, OverflowError):
            unchanged = False
        if not unchanged:
            starts_at = _future_time(app, data["starts_at"])
    if "places" in data:
        places = validate.whole_number(data["places"], "places")
    current = [r["member_id"] for r in app.db.all(
        "SELECT member_id FROM contacts WHERE trip_id = ? ORDER BY member_id", trip_id)]
    contacts = _organiser_ids(app, data["contacts"]) if "contacts" in data else current

    moved = starts_at != trip["starts_at"]
    if (title, starts_at, places, contacts) == (
            trip["title"], trip["starts_at"], trip["places"], current):
        return
    app.db.run("UPDATE trips SET title = ?, starts_at = ?, places = ? WHERE id = ?",
               title, starts_at, places, trip_id)
    app.db.run("DELETE FROM contacts WHERE trip_id = ?", trip_id)
    for member_id in contacts:
        app.db.run("INSERT INTO contacts (trip_id, member_id) VALUES (?, ?)", trip_id, member_id)
    app.record(actor, "trip_changed", trip_id=trip_id)

    trip = get(app, trip_id)
    if moved:
        # Old reminders and notices quote the old time; reminders start afresh.
        app.mail.withdraw(("reminder", "offer", "time_changed"), trip_id)
        app.db.run("DELETE FROM reminders WHERE trip_id = ?", trip_id)
        app.db.run("UPDATE bookings SET offered = 0 WHERE trip_id = ?", trip_id)
        for booking in bookings.of(app, trip_id):
            notify.member(app, "time_changed", trip, booking["member_id"])
    bookings.settle(app, trip)


def cancel(app, actor, trip_id):
    trip = get(app, trip_id)
    if trip["cancelled"]:
        return
    bookings.require_open(app, trip)
    app.db.run("UPDATE trips SET cancelled = 1 WHERE id = ?", trip_id)
    app.mail.withdraw(("reminder", "offer"), trip_id)
    app.record(actor, "trip_cancelled", trip_id=trip_id)
    for booking in bookings.of(app, trip_id):
        notify.member(app, "cancelled", trip, booking["member_id"], status="cancelled",
                      guest_name=booking["guest_name"])


def _person(app, booking):
    member = members.get(app, booking["member_id"])
    return {"member_id": member["id"], "name": members.display_name(member),
            "phone": member["phone"], "guest_name": booking["guest_name"]}


def view(app, trip, viewer, detail=False):
    """A trip as this person may see it."""
    mine = bookings.find(app, trip["id"], viewer["id"])
    me = {"status": "none"}
    if mine:
        if bookings.is_offered(app, trip, mine):
            me = {"status": "offered"}
        elif mine["status"] == "waiting":
            me = {"status": "waiting", "position": bookings.position(app, mine)}
        else:
            me = {"status": "going"}
    local = clock.parse(trip["starts_at"]).astimezone(app.settings.timezone)
    shown = {
        "id": trip["id"], "title": trip["title"], "starts_at": trip["starts_at"],
        "starts_at_local": f"{local:%Y-%m-%d %H:%M}",
        "places": trip["places"], "places_taken": bookings.places_taken(app, trip["id"]),
        "cancelled": bool(trip["cancelled"]),
        "contacts": [{"member_id": c["id"], "name": c["name"]}
                     for c in notify.contacts(app, trip["id"])],
        "me": me,
    }
    if viewer["organiser"]:
        waiting = bookings.of(app, trip["id"], "waiting")
        shown["waiting_count"] = sum(bookings.size(b) for b in waiting)
        if detail:
            shown["going"] = [_person(app, b) for b in bookings.of(app, trip["id"], "going")]
            shown["waiting"] = [_person(app, b) for b in waiting]
    elif detail and me["status"] == "going":
        # The others with a place, by short name only.
        shown["going"] = [
            {"name": members.short_name(members.get(app, b["member_id"]))
                     + (" + guest" if b["guest_name"] else "")}
            for b in bookings.of(app, trip["id"], "going") if b["member_id"] != viewer["id"]]
    return shown


def listing(app, viewer, include_past=False):
    since = "" if include_past else app.now()
    rows = app.db.all("SELECT * FROM trips WHERE starts_at > ? ORDER BY starts_at, id", since)
    return [view(app, row, viewer) for row in rows]
