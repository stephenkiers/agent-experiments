"""Setting up, changing, cancelling and viewing trips."""

from . import clock, members, validate, waitlist
from .errors import Refused


def find(app, trip_id):
    row = app.db.execute("SELECT * FROM trips WHERE id = ?", (trip_id,)).fetchone()
    if row is None:
        raise Refused(404, "there is no such trip")
    return row


def find_open(app, trip_id, now):
    """A trip that can still be joined or left."""
    trip = find(app, trip_id)
    if trip["cancelled"]:
        raise Refused(409, "that trip has been cancelled")
    if now >= trip["starts_at"]:
        raise Refused(409, "that trip has already started")
    return trip


def _contact_ids(app, value):
    if not isinstance(value, list):
        raise Refused(400, "contacts must be a list of organisers' member ids")
    ids = set()
    for member_id in value:
        if not members.find(app, member_id)["organiser"]:
            raise Refused(400, "only organisers can be trip contacts")
        ids.add(member_id)
    return ids


def _set_contacts(app, trip_id, ids):
    app.db.execute("DELETE FROM contacts WHERE trip_id = ?", (trip_id,))
    app.db.executemany("INSERT INTO contacts VALUES (?, ?)", [(trip_id, i) for i in ids])


def create(app, request):
    body = request.body
    title = validate.text(body.get("title"), "title")
    starts_at = validate.future_time(body.get("starts_at"), "starts_at", request.now)
    places = validate.whole_number(body.get("places"), "places")
    contacts = (
        _contact_ids(app, body["contacts"]) if "contacts" in body else {request.member["id"]}
    )
    trip_id = app.db.execute(
        "INSERT INTO trips (title, starts_at, places, last_free) VALUES (?, ?, ?, ?)",
        (title, starts_at, places, places),
    ).lastrowid
    _set_contacts(app, trip_id, contacts)
    return 201, {"id": trip_id}


def update(app, request, trip_id):
    trip = find(app, trip_id)
    if trip["cancelled"]:
        raise Refused(409, "that trip has been cancelled")
    body, now = request.body, request.now
    title, starts_at, places = trip["title"], trip["starts_at"], trip["places"]
    if "title" in body:
        title = validate.text(body["title"], "title")
    if "starts_at" in body:
        starts_at = validate.future_time(body["starts_at"], "starts_at", now)
    if "places" in body:
        places = validate.whole_number(body["places"], "places")
    if "contacts" in body:
        _set_contacts(app, trip_id, _contact_ids(app, body["contacts"]))
    app.db.execute(
        "UPDATE trips SET title = ?, starts_at = ?, places = ? WHERE id = ?",
        (title, starts_at, places, trip_id),
    )

    moved = starts_at != trip["starts_at"]
    if moved:
        # Send timed emails again if their new time is still to come. If it has
        # passed, the "trip changed" email below is enough.
        if waitlist.reminder_time(app, starts_at) > now:
            app.db.execute("DELETE FROM reminded WHERE trip_id = ?", (trip_id,))
        if waitlist.alert_time(app, starts_at) > now:
            app.db.execute("UPDATE trips SET alerted = 0 WHERE id = ?", (trip_id,))
    if (moved or title != trip["title"]) and starts_at > now:
        changes = []
        if title != trip["title"]:
            changes.append(f"It is now called {title} (it was {trip['title']}).")
        if moved:
            changes.append(
                f"It now starts on {app.mail.when(starts_at)} "
                f"(it was {app.mail.when(trip['starts_at'])})."
            )
        _tell_everyone(app, trip_id, "changed", f"Trip changed: {title}", " ".join(changes))
    return 200, {}


def cancel(app, request, trip_id):
    trip = find_open(app, trip_id, request.now)
    app.db.execute("UPDATE trips SET cancelled = 1 WHERE id = ?", (trip_id,))
    _tell_everyone(
        app,
        trip_id,
        "cancelled",
        f"Cancelled: {trip['title']}",
        f"{trip['title']}, {app.mail.when(trip['starts_at'])}, has been cancelled.",
    )
    return 200, {}


def _tell_everyone(app, trip_id, kind, subject, news):
    for status in ("going", "waiting"):
        for booking in waitlist.bookings(app, trip_id, status):
            app.mail.queue(booking["email"], kind, subject, f"Hello {booking['name']},\n\n{news}")


def listing(app, request):
    include_past = request.query.get("past", "").lower() in ("1", "true", "yes")
    rows = app.db.execute(
        "SELECT * FROM trips WHERE ? OR starts_at > ? ORDER BY starts_at, id",
        (include_past, request.now),
    ).fetchall()
    return 200, {"trips": [_summary(app, trip, request.member) for trip in rows]}


def show(app, request, trip_id):
    trip = find(app, trip_id)
    view = _summary(app, trip, request.member)
    going = waitlist.bookings(app, trip_id, "going")
    if request.member["organiser"]:
        view["going"] = [_full_details(b) for b in going]
        view["waiting"] = [_full_details(b) for b in waitlist.bookings(app, trip_id, "waiting")]
        view["contacts"] = [
            row["member_id"]
            for row in app.db.execute(
                "SELECT member_id FROM contacts WHERE trip_id = ? ORDER BY member_id", (trip_id,)
            )
        ]
    elif any(b["member_id"] == request.member["id"] for b in going):
        # Ordinary members never see full names or phone numbers.
        view["going"] = [
            _short_details(b) for b in going if b["member_id"] != request.member["id"]
        ]
    return 200, view


def _summary(app, trip, viewer):
    return {
        "id": trip["id"],
        "title": trip["title"],
        "starts_at": clock.iso(trip["starts_at"]),
        "places": trip["places"],
        "places_taken": waitlist.places_taken(app, trip["id"]),
        "cancelled": bool(trip["cancelled"]),
        "your_booking": own_booking(app, trip["id"], viewer["id"]),
    }


def own_booking(app, trip_id, member_id):
    """A member's status on a trip, or None if they have not signed up."""
    for position, booking in enumerate(waitlist.bookings(app, trip_id, "waiting"), start=1):
        if booking["member_id"] == member_id:
            return {
                "status": "waiting",
                "position": position,
                "guest_name": booking["guest_name"],
                "offer_until": booking["offer_until"] and clock.iso(booking["offer_until"]),
            }
    for booking in waitlist.bookings(app, trip_id, "going"):
        if booking["member_id"] == member_id:
            return {"status": "going", "guest_name": booking["guest_name"]}
    return None


def _full_details(booking):
    return {
        "member_id": booking["member_id"],
        "name": booking["name"],
        "phone": booking["phone"],
        "guest_name": booking["guest_name"],
    }


def _short_name(name):
    """'Mary Elizabeth O'Brien' -> 'Mary O.'"""
    words = name.split()
    return words[0] if len(words) == 1 else f"{words[0]} {words[-1][0].upper()}."


def _short_details(booking):
    details = {"name": _short_name(booking["name"])}
    if booking["guest_name"]:
        details["guest_name"] = _short_name(booking["guest_name"])
    return details
