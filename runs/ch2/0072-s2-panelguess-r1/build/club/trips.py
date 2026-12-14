"""Setting trips up, changing them, and what each person may see of them."""
from . import audit, members, validate
from .clock import parse_iso
from .errors import Refused

FIELDS = ("title", "starts_at", "places", "description", "contacts")


def _checked(app, body):
    """The fields present in the request, validated."""
    validate.only(body, *FIELDS)
    values = {}
    if "title" in body:
        values["title"] = validate.text(body["title"], "title")
    if "description" in body:
        values["description"] = validate.text(body["description"], "description", 5000,
                                              required=False, multiline=True)
    if "places" in body:
        values["places"] = validate.whole_number(body["places"], "places", 1, 10_000)
    if "starts_at" in body:
        try:
            values["starts_at"] = parse_iso(body["starts_at"])
        except (ValueError, OverflowError):
            raise Refused("starts_at must be a time such as 2027-05-01T08:00:00Z")
    if "contacts" in body:
        ids = body["contacts"]
        if not isinstance(ids, list) or len(ids) > 100:
            raise Refused("contacts must be a list of organiser ids")
        for member_id in ids:
            validate.whole_number(member_id, "each contact")
            if not members.get_active(app, member_id)["organiser"]:
                raise Refused("Only organisers can be trip contacts")
        values["contacts"] = sorted(set(ids))
    return values


def _in_future(app, starts_at):
    if starts_at <= app.clock.now():
        raise Refused("A trip cannot start in the past")


def _contacts(app, trip_id):
    return [r["member_id"] for r in app.db.all(
        "SELECT member_id FROM contacts WHERE trip_id = ? ORDER BY member_id", trip_id)]


def _set_contacts(app, trip_id, ids):
    app.db.run("DELETE FROM contacts WHERE trip_id = ?", trip_id)
    for member_id in ids:
        app.db.run("INSERT INTO contacts VALUES (?, ?)", trip_id, member_id)


def create(app, actor, body):
    for field in ("title", "starts_at", "places"):
        if field not in body:
            raise Refused(f"{field} is needed")
    values = _checked(app, body)
    _in_future(app, values["starts_at"])
    trip_id = app.db.run(
        "INSERT INTO trips (title, description, starts_at, places) VALUES (?, ?, ?, ?)",
        values["title"], values.get("description", ""), values["starts_at"],
        values["places"]).lastrowid
    _set_contacts(app, trip_id, values.get("contacts", [actor["id"]]))
    audit.record(app, actor, "trip_created", trip_id, detail=(
        f"{values['title']}, {app.times.short(values['starts_at'])}, {values['places']} places"))
    return trip_id


def _editable(app, trip_id):
    trip = app.bookings.trip(trip_id)
    if trip["cancelled"]:
        raise Refused("This trip has been cancelled and cannot be changed", 409)
    if app.bookings.started(trip):
        raise Refused("This trip has already started and cannot be changed", 409)
    return trip


def _everyone_on(app, trip_id):
    return app.bookings.of_trip(trip_id, "going") + app.bookings.of_trip(trip_id, "waiting")


def update(app, actor, trip_id, body):
    trip = _editable(app, trip_id)
    values = _checked(app, body)
    old = {**dict(trip), "contacts": _contacts(app, trip_id)}
    changes = {k: v for k, v in values.items() if old[k] != v}
    if not changes:
        return
    if "starts_at" in changes:
        _in_future(app, changes["starts_at"])
    for column, value in changes.items():  # column names are limited to FIELDS
        if column != "contacts":
            app.db.run(f"UPDATE trips SET {column} = ? WHERE id = ?", value, trip_id)
    if "contacts" in changes:
        _set_contacts(app, trip_id, changes["contacts"])

    def shown(key, value):
        return app.times.short(value) if key == "starts_at" else repr(value)

    audit.record(app, actor, "trip_changed", trip_id, detail="; ".join(
        f"{k}: {shown(k, old[k])} -> {shown(k, v)}" for k, v in changes.items()))
    if "starts_at" in changes:
        app.db.run("UPDATE trips SET version = version + 1, offered_free = 0 WHERE id = ?", trip_id)
        app.db.run("UPDATE bookings SET offered = 0 WHERE trip_id = ?", trip_id)
        app.mail.discard_unsent(trip_id)
        moved = app.bookings.trip(trip_id)
        for booking in _everyone_on(app, trip_id):
            app.bookings.tell("moved", booking["member_id"], moved,
                              old_when=app.times.long(trip["starts_at"]))
    app.bookings.settle(trip_id)


def cancel(app, actor, trip_id, body):
    if app.bookings.trip(trip_id)["cancelled"]:
        return  # a second click
    trip = _editable(app, trip_id)
    reason = validate.text(body.get("reason"), "reason", 1000, required=False, multiline=True)
    app.db.run("UPDATE trips SET cancelled = 1 WHERE id = ?", trip_id)
    app.mail.discard_unsent(trip_id, kinds=("reminder", "offer", "promoted", "going", "moved"))
    audit.record(app, actor, "trip_cancelled", trip_id, detail=reason)
    for booking in _everyone_on(app, trip_id):
        app.bookings.tell("cancelled", booking["member_id"], trip,
                          reason=f"Reason: {reason}" if reason else "")


# -- what people see --------------------------------------------------------------------------

def short_name(name):
    """'Mary Jane Oliver' -> 'Mary O.'"""
    parts = name.split()
    return f"{parts[0]} {parts[-1][0].upper()}." if len(parts) > 1 else name


def summary(app, viewer, trip):
    return {
        "id": trip["id"], "title": trip["title"], "description": trip["description"],
        "starts_at": app.iso(trip["starts_at"]),
        "starts_at_local": app.times.short(trip["starts_at"]),
        "places": trip["places"], "places_taken": app.bookings.places_taken(trip["id"]),
        "cancelled": bool(trip["cancelled"]),
        "you": {**app.bookings.status(trip["id"], viewer["id"]),
                "can_accept": app.bookings.can_accept(trip, viewer["id"])},
    }


def detail(app, viewer, trip_id):
    trip = app.bookings.trip(trip_id)
    result = summary(app, viewer, trip)
    going = app.bookings.of_trip(trip_id, "going")
    if viewer["organiser"]:
        def person(b):
            entry = {"member_id": b["member_id"], "name": b["name"], "phone": b["phone"]}
            if b["guest_name"]:
                entry["guest_name"] = b["guest_name"]
            return entry
        result["going"] = [person(b) for b in going]
        result["waiting"] = [person(b) for b in app.bookings.of_trip(trip_id, "waiting")]
        result["contacts"] = _contacts(app, trip_id)
    elif any(b["member_id"] == viewer["id"] for b in going):
        # Members with a place see first names and initials only. Never phone numbers.
        result["going"] = [short_name(b["name"]) + (" + guest" if b["guest_name"] else "")
                           for b in going if b["member_id"] != viewer["id"]]
    return result


def listing(app, viewer, include_past=False):
    rows = app.db.all("SELECT * FROM trips WHERE starts_at > ? OR ? ORDER BY starts_at, id",
                      app.clock.now(), include_past)
    return [summary(app, viewer, trip) for trip in rows]
