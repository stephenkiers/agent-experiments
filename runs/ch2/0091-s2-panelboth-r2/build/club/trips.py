"""Creating, changing, cancelling and showing trips."""

from . import bookings, clock, validate
from .errors import BadInput, NotFound
from .members import short_name


def get(db, trip_id):
    trip = bookings.get_trip(db, trip_id) if 0 < trip_id < 2**62 else None
    if not trip:
        raise NotFound("no_trip", "There is no such trip.")
    return trip


def create(app, db, actor_id, body):
    title = validate.text(body.get("title"), "title", 200)
    starts_at = validate.future_time(body.get("starts_at"), app.now())
    places = validate.places(body.get("places"))
    trip_id = db.execute("INSERT INTO trips (title, starts_at, places) VALUES (?,?,?)",
                         (title, starts_at, places)).lastrowid
    db.execute("INSERT INTO contacts VALUES (?, ?)", (trip_id, actor_id))
    app.record(db, actor_id, "trip_created", trip_id=trip_id)
    return trip_id


def _set_contacts(db, trip_id, ids):
    """Replace the contacts. True if they changed."""
    if not isinstance(ids, list) or not all(type(i) is int and 0 < i < 2**62 for i in ids):
        raise BadInput("bad_contacts", "Contacts must be a list of organisers' ids.")
    for member_id in ids:
        if not db.execute("SELECT 1 FROM members WHERE id = ? AND active = 1 AND organiser = 1",
                          (member_id,)).fetchone():
            raise BadInput("bad_contacts", "Only current organisers can be contacts.")
    old = {r[0] for r in db.execute("SELECT member_id FROM contacts WHERE trip_id = ?", (trip_id,))}
    db.execute("DELETE FROM contacts WHERE trip_id = ?", (trip_id,))
    db.executemany("INSERT INTO contacts VALUES (?, ?)", [(trip_id, i) for i in set(ids)])
    return old != set(ids)


def change(app, db, actor_id, trip_id, body):
    trip = get(db, trip_id)
    bookings.check_open(app, trip)
    title, starts_at, places = trip["title"], trip["starts_at"], trip["places"]
    if "title" in body:
        title = validate.text(body["title"], "title", 200)
    if "places" in body:
        places = validate.places(body["places"])
    if "starts_at" in body:
        # Sending back the present start unchanged is fine.
        starts_at = validate.future_time(body["starts_at"], app.now())
    contacts_changed = "contacts" in body and _set_contacts(db, trip_id, body["contacts"])
    moved = starts_at != trip["starts_at"]
    if not (contacts_changed or moved or title != trip["title"] or places != trip["places"]):
        return

    free = bookings.free_places(db, trip)
    db.execute("UPDATE trips SET title = ?, starts_at = ?, places = ? WHERE id = ?",
               (title, starts_at, places, trip_id))
    app.record(db, actor_id, "trip_changed", trip_id=trip_id)
    if moved:
        _tell_new_time(app, db, trip, trip_id)
    bookings.settle(app, db, trip_id, free_before=free)


def _tell_new_time(app, db, old_trip, trip_id):
    trip = bookings.get_trip(db, trip_id)
    db.execute("UPDATE bookings SET reminded = 0, offer_told = 0 WHERE trip_id = ?", (trip_id,))
    for booking in db.execute("SELECT * FROM bookings WHERE trip_id = ? ORDER BY id",
                              (trip_id,)).fetchall():
        bookings.drop_unsent(db, booking["id"], "reminder", "free_place", "time_changed")
        bookings.send(app, db, "time_changed", trip, booking,
                      old_starts_at=app.when(old_trip["starts_at"]))


def cancel(app, db, actor_id, trip_id, body):
    trip = get(db, trip_id)
    bookings.check_open(app, trip)
    reason = validate.text(body.get("reason"), "reason", 500, required=False)
    db.execute("UPDATE trips SET cancelled = 1, cancel_reason = ? WHERE id = ?", (reason, trip_id))
    app.record(db, actor_id, "trip_cancelled", trip_id=trip_id)
    for booking in db.execute("SELECT * FROM bookings WHERE trip_id = ? ORDER BY id",
                              (trip_id,)).fetchall():
        bookings.drop_unsent(db, booking["id"], "reminder", "free_place", "going", "waiting",
                             "time_changed")
        bookings.send(app, db, "cancelled", trip, booking,
                      reason_line=f"Reason: {reason}" if reason else "")


def listing(app, db, viewer, include_past):
    rows = db.execute("SELECT * FROM trips WHERE starts_at > ? OR ? ORDER BY starts_at, id",
                      (app.now(), include_past)).fetchall()
    return [summary(app, db, trip, viewer) for trip in rows]


def summary(app, db, trip, viewer):
    booking = bookings.get_booking(db, trip["id"], viewer["id"])
    can_accept = bookings.can_accept(app, db, trip, booking)
    if not booking:
        me = {"status": "none"}
    elif can_accept:
        me = {"status": "offered"}
    elif booking["status"] == "waiting":
        me = {"status": "waiting", "position": bookings.position(db, booking)}
    else:
        me = {"status": "going"}
    contacts = db.execute(
        "SELECT m.id, m.name FROM contacts c JOIN members m ON m.id = c.member_id"
        " WHERE c.trip_id = ? ORDER BY m.id", (trip["id"],))
    return {
        "id": trip["id"],
        "title": trip["title"],
        "starts_at": clock.iso(trip["starts_at"]),
        "places": trip["places"],
        "places_taken": bookings.places_taken(db, trip["id"]),
        "cancelled": bool(trip["cancelled"]),
        "contacts": [{"member_id": c["id"],
                      "name": c["name"] if viewer["organiser"] else short_name(c["name"])}
                     for c in contacts],
        "me": me,
        "can_accept": can_accept,
    }


def detail(app, db, trip_id, viewer):
    """A trip with who is going, as far as this viewer may see."""
    trip = get(db, trip_id)
    result = summary(app, db, trip, viewer)
    people = db.execute(
        "SELECT b.status, b.guest_name, m.id, m.name, m.phone FROM bookings b"
        " JOIN members m ON m.id = b.member_id WHERE b.trip_id = ? ORDER BY b.id",
        (trip_id,)).fetchall()
    if viewer["organiser"]:
        for status in ("going", "waiting"):
            result[status] = [{"member_id": p["id"], "name": p["name"], "phone": p["phone"],
                               "guest_name": p["guest_name"]}
                              for p in people if p["status"] == status]
    elif result["me"]["status"] == "going":
        # A member with a place sees the others: short names, never phones.
        result["going"] = [{"name": short_name(p["name"]) + (" + guest" if p["guest_name"] else "")}
                           for p in people if p["status"] == "going" and p["id"] != viewer["id"]]
    return result
