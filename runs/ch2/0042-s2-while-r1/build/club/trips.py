"""Setting up, changing, cancelling and showing trips."""
from . import bookings, clock, messages, validate
from .errors import Refused, conflict, not_found

# Changes to these are emailed to everyone signed up or waiting.
ANNOUNCED = {"starts_at": "date and time", "title": "name", "meeting_point": "meeting point"}


def get(conn, trip_id):
    trip = None
    if 0 < trip_id < 2**63:
        trip = conn.execute("SELECT * FROM trips WHERE id = ?", (trip_id,)).fetchone()
    if not trip:
        raise not_found("trip")
    return trip


def _fields(ctx, body):
    """The valid trip fields present in a request body."""
    values = {}
    if "title" in body:
        values["title"] = validate.text(body, "title")
    if "starts_at" in body:
        values["starts_at"] = validate.future_time(body, "starts_at", ctx.clock.now())
    if "places" in body:
        values["places"] = validate.whole_number(body["places"], "places")
    if "meeting_point" in body:
        values["meeting_point"] = validate.text(body, "meeting_point", required=False)
    if "description" in body:
        values["description"] = validate.text(body, "description", required=False,
                                              limit=5000, multiline=True)
    return values


def _contact_ids(conn, value):
    if not isinstance(value, list) or not value:
        raise Refused("contacts must be a list of at least one organiser's member id")
    for member_id in value:
        if type(member_id) is not int or not 0 < member_id < 2**63 or not conn.execute(
                "SELECT 1 FROM members WHERE id = ? AND organiser AND active",
                (member_id,)).fetchone():
            raise Refused("every contact must be a current organiser")
    return set(value)


def _set_contacts(conn, trip_id, member_ids):
    conn.execute("DELETE FROM contacts WHERE trip_id = ?", (trip_id,))
    conn.executemany("INSERT INTO contacts VALUES (?, ?)",
                     [(trip_id, member_id) for member_id in member_ids])


def create(ctx, conn, user, body):
    for field in ("title", "starts_at", "places"):
        if field not in body:
            raise Refused(f"{field} is required")
    values = _fields(ctx, body)
    contacts = _contact_ids(conn, body["contacts"]) if "contacts" in body else {user["id"]}
    columns, marks = ", ".join(values), ", ".join("?" * len(values))  # column names are ours
    trip_id = conn.execute(f"INSERT INTO trips ({columns}) VALUES ({marks})",
                           tuple(values.values())).lastrowid
    _set_contacts(conn, trip_id, contacts)
    return 201, {"id": trip_id}


def change(ctx, conn, user, body, trip_id):
    trip = get(conn, trip_id)
    # Contacts may be changed at any time; the rest only while the trip is still to come.
    if any(field != "contacts" for field in body):
        if trip["cancelled"]:
            raise conflict("this trip has been cancelled")
        if bookings.has_started(ctx, trip):
            raise conflict("this trip has already started")
    values = _fields(ctx, body)
    if not values and "contacts" not in body:
        raise Refused("nothing to change")
    if "contacts" in body:
        _set_contacts(conn, trip_id, _contact_ids(conn, body["contacts"]))
    if values:
        _apply(ctx, conn, trip, values)
    return 200, show(ctx, conn, user, trip_id)


def _apply(ctx, conn, old, values):
    free_before = bookings.free_places(conn, old)
    columns = ", ".join(f"{column} = ?" for column in values)
    conn.execute(f"UPDATE trips SET {columns} WHERE id = ?", (*values.values(), old["id"]))
    trip = get(conn, old["id"])

    changes = []
    for field, label in ANNOUNCED.items():
        if trip[field] != old[field]:
            before, after = old[field], trip[field]
            if field == "starts_at":
                before, after = messages.when(ctx, old), messages.when(ctx, trip)
            changes.append(f"New {label}: {after or 'none'} (was {before or 'none'})")
    if trip["starts_at"] != old["starts_at"]:
        # Remind again for the new time.
        conn.execute("UPDATE bookings SET reminded = 0 WHERE trip_id = ?", (trip["id"],))
    if changes:
        for going in (True, False):
            for booking in bookings.of_trip(conn, trip["id"], going):
                messages.changed(ctx, conn, trip, booking, changes)
    bookings.refill(ctx, conn, trip, free_before)


def cancel(ctx, conn, user, body, trip_id):
    trip = get(conn, trip_id)
    if not trip["cancelled"]:
        if bookings.has_started(ctx, trip):
            raise conflict("this trip has already started")
        conn.execute("UPDATE trips SET cancelled = 1 WHERE id = ?", (trip_id,))
        for going in (True, False):
            for booking in bookings.of_trip(conn, trip_id, going):
                messages.cancelled(ctx, conn, trip, booking)
    return 200, show(ctx, conn, user, trip_id)


def _summary(conn, user, trip):
    contacts = conn.execute("SELECT member_id FROM contacts WHERE trip_id = ? "
                            "ORDER BY member_id", (trip["id"],))
    result = {
        "id": trip["id"], "title": trip["title"], "starts_at": trip["starts_at"],
        "places": trip["places"], "places_taken": bookings.places_taken(conn, trip["id"]),
        "meeting_point": trip["meeting_point"], "description": trip["description"],
        "cancelled": bool(trip["cancelled"]),
        "contacts": [row["member_id"] for row in contacts],
        "my_status": None,
    }
    mine = bookings.find(conn, trip["id"], user["id"])
    if mine:
        result["my_status"] = "going" if mine["going"] else "waiting"
        if not mine["going"]:
            result["my_position"] = bookings.waiting_position(conn, mine)
        if mine["guest_name"]:
            result["my_guest_name"] = mine["guest_name"]
    return result


def _short_name(name):
    """'Mary Anne Olsen' -> 'Mary O.'"""
    words = name.split()
    return words[0] if len(words) == 1 else f"{words[0]} {words[-1][0].upper()}."


def _contact_details(booking):
    entry = {"member_id": booking["member_id"], "name": booking["name"],
             "phone": booking["phone"]}
    if booking["guest_name"]:
        entry["guest_name"] = booking["guest_name"]
    return entry


def show(ctx, conn, user, trip_id):
    """One trip, with as much about who is coming as this user may see."""
    result = _summary(conn, user, get(conn, trip_id))
    if user["organiser"]:
        for key, going in (("going", True), ("waiting", False)):
            result[key] = [_contact_details(b) for b in bookings.of_trip(conn, trip_id, going)]
    elif result["my_status"] == "going":
        result["going"] = [{"name": _short_name(b["name"])}
                           for b in bookings.of_trip(conn, trip_id, True)
                           if b["member_id"] != user["id"]]
    return result


def view(ctx, conn, user, body, trip_id):
    return 200, show(ctx, conn, user, trip_id)


def index(ctx, conn, user, body, past=False):
    """Coming trips, soonest first; `?past=true` includes those already started."""
    since = "" if past else clock.format(ctx.clock.now())
    rows = conn.execute("SELECT * FROM trips WHERE starts_at > ? ORDER BY starts_at, id",
                        (since,)).fetchall()
    return 200, {"trips": [_summary(conn, user, trip) for trip in rows]}
