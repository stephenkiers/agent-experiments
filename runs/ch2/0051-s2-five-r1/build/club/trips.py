"""Setting up trips, and what each person sees of them."""

from . import bookings, mail
from .config import format_time
from .errors import Refused
from .fields import text, time, whole_number


def _starts_at(ctx, value):
    moment = time(value, "starts_at")
    if moment <= ctx.now:
        raise Refused(400, "starts_at must be in the future")
    return format_time(moment)


def _description(value):
    return text(value, "description", required=False, max_length=5000)


def create(ctx, actor, body):
    trip_id = ctx.run(
        "INSERT INTO trips (title, description, starts_at, places) VALUES (?, ?, ?, ?)",
        text(body.get("title"), "title"),
        _description(body.get("description", "")),
        _starts_at(ctx, body.get("starts_at")),
        whole_number(body.get("places"), "places"),
    ).lastrowid
    contacts = _contact_ids(ctx, body["contacts"]) if "contacts" in body else [actor["id"]]
    _set_contacts(ctx, trip_id, contacts)
    return trip_id


def _contact_ids(ctx, value):
    if not isinstance(value, list) or not value or any(type(i) is not int for i in value):
        raise Refused(400, "contacts must be a list of organiser ids, with at least one")
    organisers = {
        row["id"] for row in ctx.all("SELECT id FROM members WHERE organiser = 1 AND active = 1")
    }
    if not set(value) <= organisers:
        raise Refused(400, "Every contact must be an organiser")
    return sorted(set(value))


def _set_contacts(ctx, trip_id, member_ids):
    ctx.run("DELETE FROM trip_contacts WHERE trip_id = ?", trip_id)
    for member_id in member_ids:
        ctx.run("INSERT INTO trip_contacts VALUES (?, ?)", trip_id, member_id)


def contacts(ctx, trip_id):
    """The trip's contacts who are still organisers."""
    return ctx.all(
        "SELECT m.* FROM trip_contacts c JOIN members m ON m.id = c.member_id "
        "WHERE c.trip_id = ? AND m.organiser = 1 AND m.active = 1 ORDER BY m.id",
        trip_id,
    )


def update(ctx, trip_id, body):
    trip = bookings.find_trip(ctx, trip_id)
    if trip["cancelled"]:
        raise Refused(409, "This trip has been cancelled")
    unknown = set(body) - {"title", "description", "starts_at", "places", "contacts"}
    if unknown:
        raise Refused(400, f"Unknown field(s): {', '.join(sorted(unknown))}")

    changes = {}
    if "title" in body:
        changes["title"] = text(body["title"], "title")
    if "description" in body:
        changes["description"] = _description(body["description"])
    if "places" in body:
        changes["places"] = whole_number(body["places"], "places")
    if "starts_at" in body:
        new_start = format_time(time(body["starts_at"], "starts_at"))
        if new_start != trip["starts_at"]:
            if bookings.has_started(ctx, trip):
                raise Refused(409, "This trip has started, so its time cannot change")
            changes["starts_at"] = _starts_at(ctx, body["starts_at"])
    if "contacts" in body:
        _set_contacts(ctx, trip_id, _contact_ids(ctx, body["contacts"]))

    if changes:
        columns = ", ".join(f"{column} = ?" for column in changes)  # fixed names from above
        ctx.run(f"UPDATE trips SET {columns} WHERE id = ?", *changes.values(), trip_id)

    moved = "starts_at" in changes
    if moved:
        # Everyone keeps their booking, and is due a reminder and alert for the new time.
        ctx.run("UPDATE bookings SET reminded = 0, offered = 0 WHERE trip_id = ?", trip_id)
        ctx.run("UPDATE trips SET empty_alert_sent = 0 WHERE id = ?", trip_id)
        new_trip = bookings.find_trip(ctx, trip_id)
        for status in ("going", "waiting"):
            for booking in bookings.bookings_for(ctx, trip_id, status):
                mail.moved(ctx, booking, new_trip, trip["starts_at"])

    more_places = changes.get("places", 0) > trip["places"]
    if moved or more_places:
        bookings.settle(ctx, trip_id, place_freed=more_places)


def cancel(ctx, trip_id):
    trip = bookings.find_trip(ctx, trip_id)
    if trip["cancelled"]:
        return
    if bookings.has_started(ctx, trip):
        raise Refused(409, "This trip has started, so it cannot be cancelled")
    ctx.run("UPDATE trips SET cancelled = 1 WHERE id = ?", trip_id)
    for status in ("going", "waiting"):
        for booking in bookings.bookings_for(ctx, trip_id, status):
            mail.cancelled(ctx, booking, trip)


def summary(ctx, viewer, trip):
    booking = bookings.booking_of(ctx, trip["id"], viewer["id"])
    result = {
        "id": trip["id"],
        "title": trip["title"],
        "description": trip["description"],
        "starts_at": trip["starts_at"],
        "places": trip["places"],
        "places_taken": bookings.places_taken(ctx, trip["id"]),
        "cancelled": bool(trip["cancelled"]),
        "my_status": None,
    }
    if booking:
        result["my_status"] = booking["status"]
        result["my_guest_name"] = booking["guest_name"]
        if booking["status"] == "waiting":
            result["my_position"] = bookings.position_of(ctx, booking)
            result["can_accept"] = bookings.can_accept(ctx, trip, booking)
    return result


def listing(ctx, viewer, include_past):
    """Soonest first; trips that have started are left out unless asked for."""
    rows = ctx.all(
        "SELECT * FROM trips WHERE ? OR starts_at > ? ORDER BY starts_at, id",
        include_past, ctx.now_text,
    )
    return [summary(ctx, viewer, row) for row in rows]


def detail(ctx, viewer, trip_id):
    trip = bookings.find_trip(ctx, trip_id)
    result = summary(ctx, viewer, trip)
    going = bookings.bookings_for(ctx, trip_id, "going")

    if viewer["organiser"]:
        result["going"] = [_full_entry(b) for b in going]
        result["waiting"] = [_full_entry(b) for b in bookings.bookings_for(ctx, trip_id, "waiting")]
        result["contacts"] = [c["id"] for c in contacts(ctx, trip_id)]
    elif result["my_status"] == "going":
        # Short names only, never phone numbers.
        names = []
        for b in going:
            if b["member_id"] == viewer["id"]:
                continue
            names.append({"name": mail.short_name(b["name"])})
            if b["guest_name"]:
                names.append({"name": f"guest of {mail.short_name(b['name'])}"})
        result["going"] = names
    return result


def _full_entry(booking):
    entry = {
        "member_id": booking["member_id"],
        "name": booking["name"],
        "phone": booking["phone"],
    }
    if booking["guest_name"]:
        entry["guest_name"] = booking["guest_name"]
    return entry
