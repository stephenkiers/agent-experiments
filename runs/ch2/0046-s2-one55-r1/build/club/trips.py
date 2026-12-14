"""Creating, changing, cancelling and showing trips."""

from . import bookings, notices
from .context import Refused
from .members import clean_line, get_active
from .settings import format_time, parse_time


def get(ctx, trip_id):
    trip = ctx.one("SELECT * FROM trips WHERE id = ?", trip_id)
    if not trip:
        raise Refused(404, "No such trip.")
    return trip


def _clean(ctx, data):
    """Validate whichever trip fields are present in `data`."""
    fields = {}
    if "title" in data:
        fields["title"] = clean_line(data["title"], "Title")
    if "starts_at" in data:
        try:
            # A time with no offset is club time.
            starts = parse_time(data["starts_at"], assume=ctx.settings.timezone)
        except (ValueError, AttributeError, OverflowError):
            raise Refused(400, "starts_at must be an ISO 8601 time.")
        if starts <= ctx.now:
            raise Refused(400, "starts_at must be in the future.")
        fields["starts_at"] = format_time(starts)
    if "places" in data:
        if type(data["places"]) is not int or not 1 <= data["places"] <= 10000:
            raise Refused(400, "places must be a whole number, 1 or more.")
        fields["places"] = data["places"]
    if "details" in data:
        details = data["details"]
        if not isinstance(details, str) or len(details) > 5000:
            raise Refused(400, "details must be text of up to 5000 characters.")
        fields["details"] = details.strip()
    return fields


def _set_contacts(ctx, trip_id, member_ids):
    if not isinstance(member_ids, list) or any(type(i) is not int for i in member_ids):
        raise Refused(400, "contacts must be a list of member ids.")
    ctx.run("DELETE FROM trip_contacts WHERE trip_id = ?", trip_id)
    for member_id in set(member_ids):
        get_active(ctx, member_id)
        ctx.run("INSERT INTO trip_contacts VALUES (?, ?)", trip_id, member_id)


def create(ctx, organiser, data):
    for key in ("title", "starts_at", "places"):
        if key not in data:
            raise Refused(400, f"{key} is needed.")
    fields = _clean(ctx, data)
    trip_id = ctx.run(
        "INSERT INTO trips (title, starts_at, places, details) VALUES (?, ?, ?, ?)",
        fields["title"], fields["starts_at"], fields["places"],
        fields.get("details", "")).lastrowid
    _set_contacts(ctx, trip_id, data.get("contacts", [organiser["id"]]))
    return trip_id


def _people_on(ctx, trip_id):
    """Everyone going or waiting."""
    return ctx.all("SELECT m.* FROM bookings b JOIN members m ON m.id = b.member_id"
                   " WHERE b.trip_id = ? AND m.active ORDER BY b.id", trip_id)


def _check_changeable(ctx, trip):
    if trip["cancelled"]:
        raise Refused(409, "This trip has been cancelled.")
    if bookings.has_started(ctx, trip):
        raise Refused(409, "This trip has already started.")


def update(ctx, trip_id, data):
    old = get(ctx, trip_id)
    _check_changeable(ctx, old)
    new = {**dict(old), **_clean(ctx, data)}
    ctx.run("UPDATE trips SET title = ?, starts_at = ?, places = ?, details = ? WHERE id = ?",
            new["title"], new["starts_at"], new["places"], new["details"], trip_id)
    if "contacts" in data:
        _set_contacts(ctx, trip_id, data["contacts"])
    trip = get(ctx, trip_id)
    if (old["title"], old["starts_at"]) != (trip["title"], trip["starts_at"]):
        for member in _people_on(ctx, trip_id):
            notices.trip_changed(ctx, member, trip, old["title"], old["starts_at"])
    bookings.settle(ctx, trip, place_freed=trip["places"] > old["places"])


def cancel(ctx, trip_id):
    trip = get(ctx, trip_id)
    _check_changeable(ctx, trip)
    ctx.run("UPDATE trips SET cancelled = 1 WHERE id = ?", trip_id)
    for member in _people_on(ctx, trip_id):
        notices.cancelled(ctx, member, trip)


def _summary(ctx, trip, viewer):
    contacts = ctx.all("SELECT m.id, m.name FROM trip_contacts c JOIN members m"
                       " ON m.id = c.member_id WHERE c.trip_id = ? AND m.active"
                       " ORDER BY m.name, m.id", trip["id"])
    local = parse_time(trip["starts_at"]).astimezone(ctx.settings.timezone)
    return {
        "id": trip["id"],
        "title": trip["title"],
        "starts_at": trip["starts_at"],
        "starts_at_local": local.strftime("%Y-%m-%d %H:%M"),
        "places": trip["places"],
        "places_taken": bookings.places_taken(ctx, trip["id"]),
        "cancelled": bool(trip["cancelled"]),
        "details": trip["details"],
        "contacts": [{"member_id": c["id"], "name": c["name"]} for c in contacts],
        "me": bookings.state(ctx, trip, viewer["id"]),
    }


def list_all(ctx, viewer, include_past):
    """Soonest first. Trips that have started are left out unless asked for."""
    trips = ctx.all("SELECT * FROM trips ORDER BY starts_at, id")
    return [_summary(ctx, t, viewer) for t in trips
            if include_past or not bookings.has_started(ctx, t)]


def _short_name(name):
    """'Mary Olsen' becomes 'Mary O.'"""
    parts = name.split()
    return f"{parts[0]} {parts[-1][0].upper()}." if len(parts) > 1 else name


def show(ctx, viewer, trip_id):
    """One trip. What is shown about other people depends on who is asking."""
    trip = get(ctx, trip_id)
    result = _summary(ctx, trip, viewer)
    rows = ctx.all("SELECT b.member_id, b.guest_name, b.status, m.name, m.phone"
                   " FROM bookings b JOIN members m ON m.id = b.member_id"
                   " WHERE b.trip_id = ? ORDER BY b.id", trip_id)
    if viewer["organiser"]:
        for status in ("going", "waiting"):
            result[status] = [
                {"member_id": r["member_id"], "name": r["name"], "phone": r["phone"],
                 **({"guest_name": r["guest_name"]} if r["guest_name"] else {})}
                for r in rows if r["status"] == status]
    elif result["me"]["status"] == "going":
        result["going"] = [{"name": _short_name(r["name"])} for r in rows
                           if r["status"] == "going" and r["member_id"] != viewer["id"]]
    return result
