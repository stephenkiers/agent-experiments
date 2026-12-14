"""Creating, changing, cancelling and showing trips."""
from . import audit, bookings, mailer, notices, validate
from .errors import bad_input, clash, not_found


def get(tx, trip_id):
    row = tx.one("SELECT * FROM trips WHERE id = ?", trip_id)
    if row is None:
        raise not_found("There is no such trip.")
    return row


def create(tx, actor, body):
    title = validate.text(body.get("title"), "title")
    starts_at = validate.future_time(body.get("starts_at"), tx.moment)
    places = validate.places(body.get("places"))
    trip_id = tx.run("INSERT INTO trips (title, starts_at, places) VALUES (?, ?, ?)",
                     title, starts_at, places).lastrowid
    tx.run("INSERT INTO contacts (trip_id, member_id) VALUES (?, ?)", trip_id, actor["id"])
    audit.record(tx, "trip_created", by=actor, trip_id=trip_id)
    return trip_id


def change(tx, actor, trip_id, body):
    trip = get(tx, trip_id)
    bookings.require_open(tx, trip)
    title, starts_at, places = trip["title"], trip["starts_at"], trip["places"]
    if "title" in body:
        title = validate.text(body["title"], "title")
    if "starts_at" in body:
        starts_at = validate.future_time(body["starts_at"], tx.moment)
    if "places" in body:
        places = validate.places(body["places"])
    old_contacts = [person["id"] for person in notices.contacts(tx, trip_id)]
    contacts = _organiser_ids(tx, body["contacts"]) if "contacts" in body else old_contacts

    renamed_or_moved = (title, starts_at) != (trip["title"], trip["starts_at"])
    if not renamed_or_moved and places == trip["places"] and contacts == old_contacts:
        return
    free = bookings.free_places(tx, trip)
    if starts_at != trip["starts_at"]:
        _withdraw_reminders(tx, trip)
    tx.run("UPDATE trips SET title = ?, starts_at = ?, places = ? WHERE id = ?",
           title, starts_at, places, trip_id)
    tx.run("DELETE FROM contacts WHERE trip_id = ?", trip_id)
    for member_id in contacts:
        tx.run("INSERT INTO contacts (trip_id, member_id) VALUES (?, ?)", trip_id, member_id)
    audit.record(tx, "trip_changed", by=actor, trip_id=trip_id)

    if renamed_or_moved:
        new = get(tx, trip_id)
        for person in _everyone(tx, trip_id):
            notices.send(tx, person, "trip_changed", new, old_title=trip["title"],
                         old_time=notices.when(tx, trip["starts_at"]))
    bookings.settle(tx, trip_id, free_before=free)


def cancel(tx, actor, trip_id):
    trip = get(tx, trip_id)
    if trip["cancelled"]:
        return
    if bookings.has_started(tx, trip):
        raise clash("trip_started", "This trip has already started.")
    tx.run("UPDATE trips SET cancelled = 1 WHERE id = ?", trip_id)
    mailer.withdraw(tx, "kind IN ('reminder', 'place_free') AND trip_id = ?", trip_id)
    audit.record(tx, "trip_cancelled", by=actor, trip_id=trip_id)
    for person in _everyone(tx, trip_id):
        notices.send(tx, person, "trip_cancelled", trip)


def _everyone(tx, trip_id):
    return bookings.listed(tx, trip_id, "going") + bookings.listed(tx, trip_id, "waiting")


def _withdraw_reminders(tx, trip):
    """A reminder still unsent has the old time in it: drop it so that a fresh one is made."""
    for row in tx.all("SELECT member_id FROM mail WHERE kind = 'reminder' AND trip_id = ? "
                      "AND retrying = 1",
                      trip["id"]):
        bookings.forget_reminder(tx, trip, row["member_id"])
    mailer.withdraw(tx, "kind = 'reminder' AND trip_id = ?", trip["id"])


def _organiser_ids(tx, value):
    if not isinstance(value, list) or not all(type(item) is int for item in value):
        raise bad_input("contacts must be a list of organisers' member numbers.")
    organisers = {row["id"] for row in
                  tx.all("SELECT id FROM members WHERE organiser = 1 AND active = 1")}
    if not set(value) <= organisers:
        raise bad_input("Every contact must be a current organiser.")
    return list(dict.fromkeys(value))


def upcoming(tx, viewer, include_past=False):
    rows = tx.all("SELECT * FROM trips WHERE ? OR starts_at > ? ORDER BY starts_at, id",
                  include_past, tx.now)
    return [view(tx, trip, viewer) for trip in rows]


def view(tx, trip, viewer, with_people=False):
    """A trip as `viewer` may see it. Phone numbers and full names are for organisers only."""
    booking = bookings.get(tx, trip["id"], viewer["id"])
    result = {
        "id": trip["id"],
        "title": trip["title"],
        "starts_at": trip["starts_at"],
        "places": trip["places"],
        "places_taken": bookings.places_taken(tx, trip["id"]),
        "cancelled": bool(trip["cancelled"]),
        "me": _me(tx, trip, booking),
        "my_guest_name": booking["guest_name"] if booking else None,
    }
    if viewer["organiser"]:
        result["contacts"] = [person["id"] for person in notices.contacts(tx, trip["id"])]
        if with_people:
            for status in ("going", "waiting"):
                result[status] = [
                    {"member_id": p["id"], "name": p["name"], "phone": p["phone"],
                     "guest_name": p["guest_name"]}
                    for p in bookings.listed(tx, trip["id"], status)]
    elif with_people and booking and booking["status"] == "going":
        result["going"] = [
            {"name": short_name(p["name"]) + (" + guest" if p["guest_name"] else "")}
            for p in bookings.listed(tx, trip["id"], "going") if p["id"] != viewer["id"]]
    return result


def _me(tx, trip, booking):
    if booking is None:
        return {"status": "none"}
    if booking["status"] == "going":
        return {"status": "going"}
    if bookings.is_late(tx, trip) and bookings.free_places(tx, trip) > 0:
        return {"status": "offered"}
    return {"status": "waiting", "position": bookings.position(tx, booking)}


def short_name(name):
    """'Mary Jane Oliver' -> 'Mary O.'"""
    parts = name.split()
    return parts[0] if len(parts) == 1 else f"{parts[0]} {parts[-1][0].upper()}."
