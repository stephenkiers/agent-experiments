"""Setting up, changing, cancelling and showing trips."""
from . import bookings, clock, members
from .errors import Refused, invalid, not_found


def get(app, trip_id):
    row = None
    if 0 < trip_id < 2**63:
        row = app.db.execute("SELECT * FROM trips WHERE id = ?", (trip_id,)).fetchone()
    if not row:
        raise not_found("trip")
    return row


def require_open(app, trip):
    """Refuse changes to a trip that has started or been cancelled."""
    if trip["starts_at"] <= app.now_text():
        raise Refused(409, "trip_started", "This trip has already started.")
    if trip["cancelled"]:
        raise Refused(409, "trip_cancelled", "This trip has been cancelled.")


def _clean_start(app, value):
    try:
        starts_at = clock.to_text(clock.parse(value))
    except ValueError:
        raise invalid("starts_at must be a time such as 2027-05-01T08:00:00Z.")
    if starts_at <= app.now_text():
        raise invalid("The trip must start in the future.")
    return starts_at


def _clean_places(value):
    if type(value) is not int or not 1 <= value <= 100_000:
        raise invalid("places must be a whole number, 1 or more.")
    return value


def _clean_meeting_point(value):
    return members.clean_text(value, "meeting_point", required=False)


def _clean_reserve_limit(value):
    if value is not None and (type(value) is not int or not 0 <= value < 2**63):
        raise invalid("reserve_limit must be a whole number, 0 or more, or null for no limit.")
    return value


def create(app, actor, body):
    trip_id = app.db.execute(
        "INSERT INTO trips (title, starts_at, places, meeting_point, reserve_limit)"
        " VALUES (?, ?, ?, ?, ?)",
        (members.clean_text(body.get("title"), "title"), _clean_start(app, body.get("starts_at")),
         _clean_places(body.get("places")),
         _clean_meeting_point(body.get("meeting_point", "")),
         _clean_reserve_limit(body.get("reserve_limit")))).lastrowid
    app.db.execute("INSERT INTO contacts VALUES (?, ?)", (trip_id, actor["id"]))
    members.record(app, actor, "trip_created", trip_id=trip_id)
    return trip_id


def copy(app, actor, trip_id, body):
    """A new trip like an old one (which may be past or cancelled), with nobody on it."""
    trip = get(app, trip_id)
    new_id = app.db.execute(
        "INSERT INTO trips (title, starts_at, places, meeting_point, reserve_limit)"
        " VALUES (?, ?, ?, ?, ?)",
        (trip["title"], _clean_start(app, body.get("starts_at")), trip["places"],
         trip["meeting_point"], trip["reserve_limit"])).lastrowid
    # A past trip can still list someone who has since stopped being an organiser.
    app.db.execute(
        "INSERT INTO contacts SELECT ?, c.member_id FROM contacts c"
        " JOIN members m ON m.id = c.member_id"
        " WHERE c.trip_id = ? AND m.organiser = 1 AND m.active = 1", (new_id, trip_id))
    members.record(app, actor, "trip_created", trip_id=new_id)
    return new_id


def change(app, actor, trip_id, body):
    trip = get(app, trip_id)
    require_open(app, trip)
    title, starts_at, places = trip["title"], trip["starts_at"], trip["places"]
    if "title" in body:
        title = members.clean_text(body["title"], "title")
    meeting_point = trip["meeting_point"]
    if "meeting_point" in body:
        meeting_point = _clean_meeting_point(body["meeting_point"])
    if "places" in body:
        places = _clean_places(body["places"])
    reserve_limit = trip["reserve_limit"]
    if "reserve_limit" in body:
        reserve_limit = _clean_reserve_limit(body["reserve_limit"])
    if "starts_at" in body:
        try:
            unchanged = clock.to_text(clock.parse(body["starts_at"])) == starts_at
        except ValueError:
            unchanged = False
        if not unchanged:
            starts_at = _clean_start(app, body["starts_at"])
    if "contacts" in body:
        _set_contacts(app, trip_id, body["contacts"])
    app.db.execute(
        "UPDATE trips SET title = ?, starts_at = ?, places = ?, meeting_point = ?,"
        " reserve_limit = ? WHERE id = ?",
        (title, starts_at, places, meeting_point, reserve_limit, trip_id))
    members.record(app, actor, "trip_changed", trip_id=trip_id)
    new = get(app, trip_id)
    if starts_at != trip["starts_at"]:
        # Everyone keeps their place; reminders and offers start again for the new time.
        app.db.execute("DELETE FROM reminders WHERE trip_id = ?", (trip_id,))
        app.db.execute("UPDATE bookings SET offered = 0 WHERE trip_id = ?", (trip_id,))
        old_time = clock.club_time(trip["starts_at"], app.config.tz)
        for booking in bookings.for_trip(app, trip_id):
            bookings.mail_member(app, "time_changed", new, booking, old_time=old_time)
    bookings.reconcile(app, new, freed=places > trip["places"])


def _set_contacts(app, trip_id, ids):
    if not isinstance(ids, list):
        raise invalid("contacts must be a list of organiser ids.")
    for member_id in ids:
        member = members.get(app, member_id)
        if not (member["organiser"] and member["active"]):
            raise invalid("Only current organisers can be contacts.")
    app.db.execute("DELETE FROM contacts WHERE trip_id = ?", (trip_id,))
    app.db.executemany("INSERT INTO contacts VALUES (?, ?)",
                       [(trip_id, member_id) for member_id in sorted(set(ids))])


def cancel(app, actor, trip_id):
    trip = get(app, trip_id)
    if trip["cancelled"]:
        return  # a second click
    require_open(app, trip)
    app.db.execute("UPDATE trips SET cancelled = 1 WHERE id = ?", (trip_id,))
    members.record(app, actor, "trip_cancelled", trip_id=trip_id)
    for booking in bookings.for_trip(app, trip_id):
        bookings.mail_member(app, "cancelled", trip, booking)


def reopen(app, actor, trip_id):
    """Put a cancelled trip back on, with its bookings as they were."""
    trip = get(app, trip_id)
    if not trip["cancelled"]:
        return  # a second click
    if trip["starts_at"] <= app.now_text():
        raise Refused(409, "trip_started",
                      "This trip's start time has passed, so it cannot be reopened.")
    app.db.execute("UPDATE trips SET cancelled = 0 WHERE id = ?", (trip_id,))
    members.record(app, actor, "trip_reopened", trip_id=trip_id)
    # Anyone removed by an earlier version while the trip was cancelled is still booked.
    app.db.execute(
        "DELETE FROM bookings WHERE trip_id = ? AND member_id IN"
        " (SELECT id FROM members WHERE active = 0)", (trip_id,))
    # Offers made before the cancellation are void; any free place is offered again.
    app.db.execute("UPDATE bookings SET offered = 0 WHERE trip_id = ?", (trip_id,))
    trip = get(app, trip_id)
    for booking in bookings.for_trip(app, trip_id):
        bookings.mail_member(app, "reopened", trip, booking)
    bookings.reconcile(app, trip)


def view(app, trip, viewer):
    """A trip as `viewer` is allowed to see it in the list."""
    booked = bookings.for_trip(app, trip["id"])
    mine = next((b for b in booked if b["member_id"] == viewer["id"]), None)
    contacts = app.db.execute(
        "SELECT member_id FROM contacts WHERE trip_id = ? ORDER BY member_id", (trip["id"],))
    return {
        "id": trip["id"], "title": trip["title"], "starts_at": trip["starts_at"],
        "meeting_point": trip["meeting_point"],
        "places": trip["places"], "places_taken": bookings.places_taken(booked),
        "reserve_limit": trip["reserve_limit"],
        "cancelled": bool(trip["cancelled"]),
        "contacts": [row["member_id"] for row in contacts],
        "me": bookings.standing(app, trip, viewer["id"], offers=True),
        "my_guest_name": mine["guest_name"] if mine else None,
    }


def short_name(name):
    """"Mary Olsen" -> "Mary O."."""
    parts = name.split()
    return f"{parts[0]} {parts[-1][0].upper()}." if len(parts) > 1 else name


def detail(app, trip_id, viewer):
    """One trip, with the people on it for those allowed to see them."""
    trip = get(app, trip_id)
    result = view(app, trip, viewer)
    booked = bookings.for_trip(app, trip_id)
    going = [b for b in booked if b["status"] == "going"]
    if viewer["organiser"]:
        for status in ("going", "waiting"):
            result[status] = [
                {"member_id": b["member_id"], "name": b["name"], "phone": b["phone"],
                 "guest_name": b["guest_name"]} for b in booked if b["status"] == status]
    elif any(b["member_id"] == viewer["id"] for b in going):
        result["going"] = []
        for b in going:
            name = short_name(b["name"])
            result["going"].append({"name": name})
            if b["guest_name"]:
                result["going"].append({"name": f"{name} + guest"})
    return result


def booked_by(app, member):
    """The upcoming trips `member` has a booking on, soonest first, cancelled ones left out."""
    rows = app.db.execute(
        "SELECT t.* FROM trips t JOIN bookings b ON b.trip_id = t.id"
        " WHERE b.member_id = ? AND t.cancelled = 0 AND t.starts_at > ?"
        " ORDER BY t.starts_at, t.id", (member["id"], app.now_text())).fetchall()
    result = []
    for trip in rows:
        entry = {key: trip[key] for key in ("id", "title", "starts_at", "meeting_point")}
        entry["status"] = bookings.standing(app, trip, member["id"], offers=True)["status"]
        if entry["status"] != "going":
            # standing() gives no position with an offer, so look it up in the queue.
            queue = [b["member_id"] for b in bookings.waiting(app, trip["id"])]
            entry["position"] = queue.index(member["id"]) + 1
        result.append(entry)
    return result


def stats(app):
    """The committee's numbers: current members, and trips not started or cancelled."""
    members_now = app.db.execute("SELECT COUNT(*) FROM members WHERE active = 1").fetchone()[0]
    upcoming = app.db.execute(
        "SELECT * FROM trips WHERE cancelled = 0 AND starts_at > ?", (app.now_text(),)).fetchall()
    booked = [bookings.for_trip(app, trip["id"]) for trip in upcoming]
    return {
        "members": members_now,
        "upcoming_trips": len(upcoming),
        "places": sum(trip["places"] for trip in upcoming),
        "places_taken": sum(bookings.places_taken(b) for b in booked),
        "waiting": sum(b["status"] == "waiting" for each in booked for b in each),
    }


def listing(app, viewer, include_past):
    rows = app.db.execute(
        "SELECT * FROM trips WHERE ? OR starts_at > ? ORDER BY starts_at, id",
        (include_past, app.now_text())).fetchall()
    return [view(app, row, viewer) for row in rows]
