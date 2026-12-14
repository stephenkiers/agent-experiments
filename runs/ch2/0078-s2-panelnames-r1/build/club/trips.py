"""Setting trips up, changing and cancelling them, and showing them."""

from . import bookings, mail, validate
from .clock import iso, parse_time
from .errors import Refused


def _start_time(tx, value):
    try:
        starts_at = parse_time(value)
    except (ValueError, TypeError, AttributeError, OverflowError):
        raise Refused(400, "Please give the start time like 2027-05-01T08:00:00Z.") from None
    if starts_at <= tx.now:
        raise Refused(400, "The trip must start in the future.")
    return starts_at


FIELDS = {
    "title": lambda tx, value: validate.line(value, "title"),
    "starts_at": _start_time,
    "places": lambda tx, value: validate.whole_number(value, "number of places"),
    "description": lambda tx, value: validate.paragraphs(value, "description"),
}
FIXED_ONCE_STARTED = ("title", "starts_at", "places")


def create(tx, actor, data):
    values = {name: check(tx, data.get(name)) for name, check in FIELDS.items()}
    trip_id = tx.run(
        "INSERT INTO trips (title, starts_at, places, description) VALUES (?, ?, ?, ?)",
        *values.values()).lastrowid
    tx.run("INSERT INTO contacts (trip_id, member_id) VALUES (?, ?)", trip_id, actor["id"])
    tx.record(actor["id"], "trip_create", trip_id=trip_id)
    return trip_id


def _contact_ids(tx, value):
    if not isinstance(value, list) or any(type(item) is not int for item in value):
        raise Refused(400, "Please give the contacts as a list of organiser ID numbers.")
    for member_id in value:
        if not tx.one("SELECT 1 FROM members WHERE id = ? AND organiser = 1 AND active = 1", member_id):
            raise Refused(400, "Only current organisers can be contacts for a trip.")
    return sorted(set(value))


def update(tx, actor, trip_id, data):
    bookings.settle(tx, trip_id)
    trip = bookings.get_trip(tx, trip_id)
    if trip["cancelled"]:
        raise Refused(409, "This trip has been cancelled, so it can't be changed.")

    changes = {}
    for name, check in FIELDS.items():
        if name not in data:
            continue
        if bookings.has_started(tx, trip) and name in FIXED_ONCE_STARTED:
            raise Refused(409, "This trip has already started, so that can't be changed.")
        value = check(tx, data[name])
        if value != trip[name]:
            changes[name] = value
    contacts = _contact_ids(tx, data["contacts"]) if "contacts" in data else None
    if contacts == [row["id"] for row in mail.contacts_of(tx, trip_id)]:
        contacts = None
    if not changes and contacts is None:
        return

    for name, value in changes.items():  # names come from FIELDS, never from the request
        tx.run(f"UPDATE trips SET {name} = ? WHERE id = ?", value, trip_id)
    if contacts is not None:
        tx.run("DELETE FROM contacts WHERE trip_id = ?", trip_id)
        for member_id in contacts:
            tx.run("INSERT INTO contacts (trip_id, member_id) VALUES (?, ?)", trip_id, member_id)
    tx.record(actor["id"], "trip_update", trip_id=trip_id)

    if "starts_at" in changes:
        tx.run("DELETE FROM reminders WHERE trip_id = ?", trip_id)  # a new date earns a new one
        # An offer's deadline was worked out from the old date, so it is made afresh.
        tx.run("UPDATE bookings SET offer_expires_at = NULL, late_notified = 0 WHERE trip_id = ?",
               trip_id)
        changed = bookings.get_trip(tx, trip_id)
        for row in bookings.on_trip(tx, trip_id):
            bookings.notify(tx, "trip_changed", changed, row)
    bookings.settle(tx, trip_id)


def cancel(tx, actor, trip_id, data):
    reason = validate.paragraphs(data.get("reason"), "reason", limit=1000)
    trip = bookings.get_trip(tx, trip_id)
    if trip["cancelled"]:
        raise Refused(409, "This trip has already been cancelled.")
    if bookings.has_started(tx, trip):
        raise Refused(409, "This trip has already started, so it can't be cancelled.")
    tx.run("UPDATE trips SET cancelled = 1, cancel_reason = ? WHERE id = ?", reason, trip_id)
    tx.run("UPDATE bookings SET offer_expires_at = NULL, late_notified = 0 WHERE trip_id = ?", trip_id)
    for row in bookings.on_trip(tx, trip_id):
        bookings.notify(tx, "trip_cancelled", trip, row, reason=reason)
    tx.record(actor["id"], "trip_cancel", trip_id=trip_id)


def short_name(member):
    """'Mary O.', which is all that other members see."""
    words = member["name"].split()
    if member["erased"] or len(words) < 2:
        return member["name"]
    return f"{words[0]} {words[-1][0].upper()}."


def view(tx, viewer, trip_id, *, detail):
    """One trip as this viewer may see it. `detail` adds the lists of people."""
    trip = bookings.get_trip(tx, trip_id)
    rows = bookings.on_trip(tx, trip_id)
    result = {
        "id": trip["id"],
        "title": trip["title"],
        "starts_at": iso(trip["starts_at"]),
        "places": trip["places"],
        "places_taken": bookings.places_taken(rows),
        "description": trip["description"],
        "cancelled": bool(trip["cancelled"]),
        "cancel_reason": trip["cancel_reason"],
        "contacts": [{"member_id": row["id"], "name": row["name"]}
                     for row in mail.contacts_of(tx, trip_id)],
        "me": bookings.my_view(tx, trip, rows, viewer["id"]),
    }
    if viewer["organiser"]:
        result["waiting_count"] = sum(bookings.size(row) for row in bookings.waiting(rows))
    if not detail:
        return result

    people = {row["id"]: row for row in tx.all(
        "SELECT m.* FROM members m JOIN bookings b ON b.member_id = m.id WHERE b.trip_id = ?", trip_id)}
    going = [row for row in rows if row["status"] == "going"]

    def full(row):
        person = people[row["member_id"]]
        return {"member_id": person["id"], "name": person["name"], "phone": person["phone"],
                "guest_name": row["guest_name"]}

    if viewer["organiser"]:
        result["going"] = [full(row) for row in going]
        result["waiting"] = [{**full(row), "offer_expires_at": iso(row["offer_expires_at"])}
                             for row in bookings.waiting(rows)]
    elif any(row["member_id"] == viewer["id"] for row in going):
        result["going"] = [
            {"name": short_name(people[row["member_id"]]) + (" + guest" if row["guest_name"] else "")}
            for row in going if row["member_id"] != viewer["id"]
        ]
    return result


def listing(tx, viewer, *, include_past):
    rows = tx.all("SELECT id FROM trips WHERE starts_at > ? ORDER BY starts_at, id",
                  -(2 ** 62) if include_past else tx.now)
    for row in rows:
        bookings.settle(tx, row["id"])
    return [view(tx, viewer, row["id"], detail=False) for row in rows]
