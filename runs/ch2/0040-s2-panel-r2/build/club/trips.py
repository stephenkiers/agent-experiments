"""Setting up, changing, cancelling and showing trips."""

from . import bookings, clock, history, notices, reminders, validate
from .errors import Refused

MAX_PLACES = 10_000


def _contact_ids(tx, data):
    ids = data["contacts"]
    if not isinstance(ids, list) or not all(type(item) is int for item in ids):
        raise Refused(400, "contacts must be a list of organiser ids")
    for member_id in ids:
        if not tx.execute("SELECT 1 FROM members WHERE id = ? AND active = 1 AND organiser = 1",
                          (member_id,)).fetchone():
            raise Refused(400, f"member {member_id} is not an organiser")
    return sorted(set(ids))


def _set_contacts(tx, trip_id, ids):
    tx.execute("DELETE FROM contacts WHERE trip_id = ?", (trip_id,))
    tx.executemany("INSERT INTO contacts VALUES (?, ?)", [(trip_id, i) for i in ids])


def create(app, tx, actor, data):
    title = validate.text(data, "title")
    starts_at = validate.future_time(data, "starts_at", app.clock.now())
    places = validate.number(data, "places", 1, MAX_PLACES)
    description = validate.paragraph(data, "description")
    contacts = _contact_ids(tx, data) if "contacts" in data else [actor["id"]]
    trip_id = tx.execute(
        "INSERT INTO trips (title, description, starts_at, places) VALUES (?, ?, ?, ?)",
        (title, description, clock.iso(starts_at), places),
    ).lastrowid
    _set_contacts(tx, trip_id, contacts)
    history.record(app, tx, actor, "created trip", trip_id,
                   detail=f"{title}, {clock.iso(starts_at)}, {places} places")
    return {"id": trip_id}


def update(app, tx, actor, trip_id, data):
    trip = bookings.get_trip(tx, trip_id)
    changes = {}
    if "title" in data:
        changes["title"] = validate.text(data, "title")
    if "description" in data:
        changes["description"] = validate.paragraph(data, "description")
    if "starts_at" in data:
        changes["starts_at"] = data["starts_at"]
    if "places" in data:
        changes["places"] = validate.number(data, "places", 1, MAX_PLACES)
    if changes:
        if bookings.has_started(app, trip):
            raise Refused(409, "this trip has already started")
        if trip["cancelled"]:
            raise Refused(409, "this trip has been cancelled")
        if "starts_at" in changes:
            changes["starts_at"] = clock.iso(
                validate.future_time(data, "starts_at", app.clock.now()))
    changes = {key: value for key, value in changes.items() if value != trip[key]}

    if "contacts" in data:
        contacts = _contact_ids(tx, data)
        _set_contacts(tx, trip_id, contacts)
        history.record(app, tx, actor, "changed contacts", trip_id, detail=str(contacts))
    if not changes:
        return {}

    free_before = bookings.free_places(tx, trip)
    for column, value in changes.items():  # column names are the fixed ones above
        tx.execute(f"UPDATE trips SET {column} = ? WHERE id = ?", (value, trip_id))
    history.record(app, tx, actor, "changed trip", trip_id, detail="; ".join(
        f"{key}: {trip[key]} -> {value}" for key, value in changes.items()))
    changed = bookings.get_trip(tx, trip_id)

    news = []
    if "title" in changes:
        news.append(f"It was called '{trip['title']}'.")
    if "starts_at" in changes:
        old = app.config.local_time(clock.parse(trip["starts_at"]))
        news.append(f"It was on {old}. You keep your booking; drop out if you can't make it.")
        tx.execute("UPDATE bookings SET reminded = 0 WHERE trip_id = ?", (trip_id,))
        app.mailer.withdraw(tx, trip_id)
    if "description" in changes:
        news.append("The details have changed.")
    if news:  # a change in the number of places alone is not news to members
        for status in ("going", "waiting"):
            for booking in bookings.booked(tx, trip_id, status):
                notices.to_booking(app, tx, "changed", changed, booking["member_id"],
                                   news="\n".join(news))
    bookings.settle(app, tx, trip_id, free_before)
    reminders.send_due(app, tx, trip_id)
    return {}


def cancel(app, tx, actor, trip_id, data):
    trip = bookings.get_trip(tx, trip_id)
    if trip["cancelled"]:
        return {}
    if bookings.has_started(app, trip):
        raise Refused(409, "this trip has already started")
    reason = validate.paragraph(data, "reason")
    tx.execute("UPDATE trips SET cancelled = 1 WHERE id = ?", (trip_id,))
    history.record(app, tx, actor, "cancelled trip", trip_id, detail=reason)
    app.mailer.withdraw(tx, trip_id)
    for status in ("going", "waiting"):
        for booking in bookings.booked(tx, trip_id, status):
            notices.to_booking(app, tx, "cancelled", trip, booking["member_id"],
                               reason_line=f"Reason: {reason}\n" if reason else "")
    return {}


def _short_name(name):
    parts = name.split()
    return f"{parts[0]} {parts[-1][0].upper()}." if len(parts) > 1 else name


def _full_entry(booking):
    guests = bookings.guests_of(booking)
    return {"member_id": booking["member_id"], "name": booking["name"],
            "phone": booking["phone"], "guest_name": ", ".join(guests) or None}


def view(app, tx, viewer, trip, detail=False):
    """A trip as this viewer may see it. `detail` adds the lists of people."""
    going = bookings.booked(tx, trip["id"], "going")
    waiting = bookings.booked(tx, trip["id"], "waiting")
    mine = bookings.current(tx, trip["id"], viewer["id"])
    result = {
        "id": trip["id"], "title": trip["title"], "description": trip["description"],
        "starts_at": trip["starts_at"],
        "starts_at_local": app.config.local_time(clock.parse(trip["starts_at"])),
        "places": trip["places"],
        "places_taken": sum(bookings.party_size(b) for b in going),
        "cancelled": bool(trip["cancelled"]),
        "going_count": sum(bookings.party_size(b) for b in going),
        "waiting_count": sum(bookings.party_size(b) for b in waiting),
        "my_status": mine["status"] if mine else None,
        "my_position": (bookings.position(tx, trip["id"], viewer["id"])
                        if mine and mine["status"] == "waiting" else None),
        "my_guest_name": (", ".join(bookings.guests_of(mine)) or None) if mine else None,
    }
    if viewer["organiser"]:
        result["contacts"] = [row["member_id"] for row in tx.execute(
            "SELECT member_id FROM contacts WHERE trip_id = ? ORDER BY member_id", (trip["id"],))]
    if detail and viewer["organiser"]:
        result["going"] = [_full_entry(b) for b in going]
        result["waiting"] = [_full_entry(b) for b in waiting]
    elif detail and mine and mine["status"] == "going":
        # Other members get first name and initial only: no phones, no guest names.
        result["going"] = [
            {"name": _short_name(b["name"]) + (" + guest" if bookings.guests_of(b) else "")}
            for b in going if b["member_id"] != viewer["id"]]
    return result


def listing(app, tx, viewer, include_past):
    now = "" if include_past else clock.iso(app.clock.now())
    rows = tx.execute("SELECT * FROM trips WHERE starts_at > ? ORDER BY starts_at, id",
                      (now,)).fetchall()
    return {"trips": [view(app, tx, viewer, trip) for trip in rows]}
