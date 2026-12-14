"""Creating, changing, cancelling and showing trips."""
from . import bookings, clock, members, messages, validate
from .errors import Refused

FIELDS = {"title", "description", "starts_at", "places", "contacts"}


def get(tx, trip_id):
    row = None
    if 0 < trip_id < 2**63:
        row = tx.one("SELECT * FROM trips WHERE id = ?", trip_id)
    if row is None:
        raise Refused(404, "no such trip")
    return row


def _skip_passed_alert(tx, trip_id):
    """A trip created or moved to inside the alert period gets no empty-place email."""
    tx.run(
        "UPDATE trips SET alert_checked_for = starts_at WHERE id = ? AND starts_at - ? < ?",
        trip_id, tx.now, tx.config["empty_place_alert_hours"] * 3600,
    )


def create(tx, actor, data):
    trip_id = tx.run(
        "INSERT INTO trips (title, description, starts_at, places) VALUES (?, ?, ?, ?)",
        validate.text(data.get("title"), "title"),
        validate.description(data.get("description", "")),
        validate.future_time(data.get("starts_at"), "starts_at", tx.now),
        validate.whole_number(data.get("places"), "places"),
    ).lastrowid
    tx.run("INSERT INTO contacts (trip_id, member_id) VALUES (?, ?)", trip_id, actor["id"])
    _skip_passed_alert(tx, trip_id)
    return trip_id


def _set_contacts(tx, trip_id, ids):
    if not isinstance(ids, list):
        raise Refused(400, "contacts must be a list of organisers' member ids")
    chosen = set()
    for member_id in ids:
        if not members.get(tx, member_id)["organiser"]:
            raise Refused(400, "contacts must be organisers")
        chosen.add(member_id)
    tx.run("DELETE FROM contacts WHERE trip_id = ?", trip_id)
    for member_id in chosen:
        tx.run("INSERT INTO contacts (trip_id, member_id) VALUES (?, ?)", trip_id, member_id)


def _booked_members(tx, trip_id):
    return tx.all(
        "SELECT members.* FROM bookings JOIN members ON members.id = member_id "
        "WHERE trip_id = ? AND active ORDER BY bookings.id", trip_id,
    )


def update(tx, trip_id, data):
    old = get(tx, trip_id)
    if not data or set(data) - FIELDS:
        raise Refused(400, f"you can change: {', '.join(sorted(FIELDS))}")
    if old["cancelled"]:
        raise Refused(409, "this trip has been cancelled")
    started = old["starts_at"] <= tx.now
    if started and {"starts_at", "places"} & set(data):
        raise Refused(409, "this trip has already started")

    new = dict(old)
    if "title" in data:
        new["title"] = validate.text(data["title"], "title")
    if "description" in data:
        new["description"] = validate.description(data["description"])
    if "starts_at" in data:
        new["starts_at"] = validate.future_time(data["starts_at"], "starts_at", tx.now)
    if "places" in data:
        new["places"] = validate.whole_number(data["places"], "places")
    if "contacts" in data:
        _set_contacts(tx, trip_id, data["contacts"])

    free = bookings.free_places(tx, old)
    tx.run("UPDATE trips SET title = ?, description = ?, starts_at = ?, places = ? "
           "WHERE id = ?",
           new["title"], new["description"], new["starts_at"], new["places"], trip_id)
    if new["starts_at"] != old["starts_at"]:
        _skip_passed_alert(tx, trip_id)

    moved = new["starts_at"] != old["starts_at"]
    if not started and (moved or new["title"] != old["title"]):
        for member in _booked_members(tx, trip_id):
            messages.trip_changed(tx, member, new, old)
    bookings.fill(tx, trip_id, free)


def cancel(tx, trip_id):
    trip = get(tx, trip_id)
    if trip["cancelled"]:
        return
    if trip["starts_at"] <= tx.now:
        raise Refused(409, "this trip has already started")
    tx.run("UPDATE trips SET cancelled = 1 WHERE id = ?", trip_id)
    for member in _booked_members(tx, trip_id):
        messages.trip_cancelled(tx, member, trip)


def _summary(tx, trip, viewer):
    result = {
        "id": trip["id"],
        "title": trip["title"],
        "description": trip["description"],
        "starts_at": clock.iso(trip["starts_at"]),
        "places": trip["places"],
        "places_taken": bookings.taken(tx, trip["id"]),
        "cancelled": bool(trip["cancelled"]),
        "my_status": None,
    }
    mine = bookings.find(tx, trip["id"], viewer["id"])
    if mine is not None:
        result["my_status"] = mine["status"]
        result["my_guest_name"] = mine["guest_name"]
        if mine["status"] == "waiting":
            result["my_position"] = bookings.position(tx, mine)
    return result


def listing(tx, viewer, include_past):
    rows = tx.all("SELECT * FROM trips WHERE ? OR starts_at > ? ORDER BY starts_at, id",
                  include_past, tx.now)
    return [_summary(tx, trip, viewer) for trip in rows]


def short_name(name):
    """'Mary Jane O'Neill' becomes 'Mary O.'"""
    words = name.split()
    return words[0] if len(words) < 2 else f"{words[0]} {words[-1][0].upper()}."


def detail(tx, trip_id, viewer):
    """One trip. Names and phone numbers shown depend on who is asking."""
    trip = get(tx, trip_id)
    result = _summary(tx, trip, viewer)
    if not viewer["organiser"] and result["my_status"] != "going":
        return result

    rows = tx.all(
        "SELECT member_id, name, phone, status, guest_name FROM bookings "
        "JOIN members ON members.id = member_id WHERE trip_id = ? ORDER BY bookings.id",
        trip_id,
    )
    if viewer["organiser"]:
        for status in ("going", "waiting"):
            result[status] = [
                {key: row[key] for key in ("member_id", "name", "phone", "guest_name")}
                for row in rows if row["status"] == status
            ]
        result["contacts"] = [
            row["member_id"] for row in tx.all(
                "SELECT member_id FROM contacts WHERE trip_id = ? ORDER BY member_id", trip_id)
        ]
    else:
        result["going"] = [
            {"name": short_name(row["name"]),
             "guest_name": row["guest_name"] and short_name(row["guest_name"])}
            for row in rows
            if row["status"] == "going" and row["member_id"] != viewer["id"]
        ]
    return result
