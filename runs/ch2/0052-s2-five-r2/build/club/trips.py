"""Setting trips up, changing and cancelling them, and showing them."""
from . import bookings, members, messages
from .clock import fmt
from .errors import ApiError
from .fields import future_time, text, whole_number


def create(app, organiser, data):
    title = text(data.get("title"), "title")
    description = text(data.get("description", ""), "description", required=False)
    starts_at = future_time(data.get("starts_at"), "starts_at", app.clock.now())
    places = whole_number(data.get("places"), "places")
    contacts = _organiser_ids(app, data["contacts"]) if "contacts" in data else [organiser["id"]]
    trip_id = app.run(
        "INSERT INTO trips (title, description, starts_at, places) VALUES (?, ?, ?, ?)",
        title, description, starts_at, places).lastrowid
    _set_contacts(app, trip_id, contacts)
    return trip_id


def update(app, trip_id, data):
    trip = bookings.get_trip(app, trip_id)
    changes = {}
    if "title" in data:
        changes["title"] = text(data["title"], "title")
    if "description" in data:
        changes["description"] = text(data["description"], "description", required=False)
    # The time and size of a trip that is over or off are part of the record.
    if "starts_at" in data or "places" in data:
        bookings.check_open(app, trip)
    if "starts_at" in data:
        starts_at = future_time(data["starts_at"], "starts_at", app.clock.now())
        if starts_at != trip["starts_at"]:
            changes["starts_at"] = starts_at
    if "places" in data:
        changes["places"] = whole_number(data["places"], "places")
    contacts = _organiser_ids(app, data["contacts"]) if "contacts" in data else None

    # Column names come from the fixed set above, never from the request.
    for column, value in changes.items():
        app.run(f"UPDATE trips SET {column} = ? WHERE id = ?", value, trip_id)
    if contacts is not None:
        _set_contacts(app, trip_id, contacts)

    updated = bookings.get_trip(app, trip_id)
    moved = "starts_at" in changes
    if moved:
        # A new date gets its own reminder and empty-place alert.
        app.run("UPDATE trips SET alerted = 0 WHERE id = ?", trip_id)
        app.run("UPDATE bookings SET reminded = 0 WHERE trip_id = ?", trip_id)
        for status in ("going", "waiting"):
            for booking in bookings.of_trip(app, trip_id, status):
                messages.rescheduled(app, booking, updated, trip["starts_at"])
    more_places = updated["places"] > trip["places"]
    # A trip moved out of the late window goes back to moving people up by itself.
    if more_places or (moved and not bookings.in_late_window(app, updated)):
        bookings.fill(app, updated)


def cancel(app, trip_id):
    trip = bookings.get_trip(app, trip_id)
    bookings.check_open(app, trip)
    app.run("UPDATE trips SET cancelled = 1 WHERE id = ?", trip_id)
    for status in ("going", "waiting"):
        for booking in bookings.of_trip(app, trip_id, status):
            messages.cancelled(app, booking, trip)


def _organiser_ids(app, value):
    if not isinstance(value, list) or not value:
        raise ApiError(400, "'contacts' must be a list of at least one organiser's id.")
    ids = []
    for item in value:
        member = members.get(app, whole_number(item, "contacts"))
        if not member["organiser"]:
            raise ApiError(400, "Trip contacts must be organisers.")
        ids.append(member["id"])
    return sorted(set(ids))


def _set_contacts(app, trip_id, member_ids):
    app.run("DELETE FROM contacts WHERE trip_id = ?", trip_id)
    for member_id in member_ids:
        app.run("INSERT INTO contacts VALUES (?, ?)", trip_id, member_id)


def contacts_of(app, trip_id):
    return app.all("SELECT m.* FROM contacts c JOIN members m ON m.id = c.member_id "
                   "WHERE c.trip_id = ? ORDER BY m.id", trip_id)


# --- Showing trips ---------------------------------------------------------

def listing(app, viewer, include_past):
    rows = app.all("SELECT * FROM trips WHERE ? OR starts_at > ? ORDER BY starts_at, id",
                   include_past, fmt(app.clock.now()))
    return {"trips": [summary(app, viewer, trip) for trip in rows]}


def summary(app, viewer, trip) -> dict:
    result = {
        "id": trip["id"],
        "title": trip["title"],
        "description": trip["description"],
        "starts_at": trip["starts_at"],
        "places": trip["places"],
        "places_taken": bookings.places_taken(app, trip["id"]),
        "cancelled": bool(trip["cancelled"]),
        "your_status": None,
    }
    booking = bookings.find(app, trip["id"], viewer["id"])
    if booking:
        result["your_status"] = booking["status"]
        result["your_guest"] = booking["guest_name"]
        if booking["status"] == "waiting":
            result["your_position"] = bookings.position(app, booking)
    return result


def detail(app, viewer, trip_id) -> dict:
    """One trip. What it says about other people depends on who is asking."""
    trip = bookings.get_trip(app, trip_id)
    result = summary(app, viewer, trip)
    contacts = contacts_of(app, trip_id)
    result["contact_names"] = [members.short_name(c["name"]) for c in contacts]
    if viewer["organiser"]:
        result["contacts"] = [c["id"] for c in contacts]
        for status in ("going", "waiting"):
            result[status] = [
                {"member_id": b["member_id"], "name": b["name"], "phone": b["phone"],
                 "guest_name": b["guest_name"]}
                for b in bookings.of_trip(app, trip_id, status)]
    elif result["your_status"] == "going":
        # Short names only, and nothing about guests but whose they are.
        others = []
        for b in bookings.of_trip(app, trip_id, "going"):
            if b["member_id"] == viewer["id"]:
                continue
            name = members.short_name(b["name"])
            others.append({"name": name})
            if b["guest_name"]:
                others.append({"name": f"guest of {name}"})
        result["going"] = others
    return result
