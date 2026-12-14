"""Setting trips up, changing and cancelling them, and showing them."""
import json

from . import auditlog, bookings, clock, members, notify
from .errors import Refused

MAX_PLACES = 10000


def get(app, trip_id):
    row = app.db.one("SELECT * FROM trips WHERE id = ?", trip_id) if trip_id < 2 ** 62 else None
    if row is None:
        raise Refused("There is no such trip.", 404)
    return row


def _starts_at(app, value):
    try:
        when = clock.parse(value)
    except (ValueError, OverflowError):
        raise Refused("starts_at must be a time like 2027-05-01T08:00:00Z.", 400) from None
    if when <= app.clock.now():
        raise Refused("A trip must start in the future.", 400)
    return clock.iso(when)


def _places(value):
    if type(value) is not int or not 1 <= value <= MAX_PLACES:
        raise Refused("places must be a whole number, at least 1.", 400)
    return value


def _contact_ids(app, value):
    if not isinstance(value, list):
        raise Refused("contacts must be a list of organisers' member ids.", 400)
    for member_id in value:
        member = members.get(app, member_id)
        if not (member["active"] and member["organiser"]):
            raise Refused("Only organisers can be a trip's contacts.", 400)
    return sorted(set(value))


def contact_ids(app, trip_id):
    return [row["member_id"] for row in app.db.all(
        "SELECT member_id FROM trip_contacts WHERE trip_id = ? ORDER BY member_id", trip_id)]


def create(app, actor, data):
    fields = dict(title=members.clean_text(data.get("title"), "title", limit=200),
                  starts_at=_starts_at(app, data.get("starts_at")),
                  places=_places(data.get("places")))
    trip_id = app.db.insert("trips", **fields)
    app.db.insert("trip_contacts", trip_id=trip_id, member_id=actor["id"])
    auditlog.record(app, actor, "trip_created", trip_id, **fields)
    return trip_id


def update(app, actor, trip, data):
    bookings.check_open(app, trip)
    unknown = set(data) - {"title", "starts_at", "places", "contacts"}
    if unknown:
        raise Refused(f"Unknown fields: {', '.join(sorted(unknown))}", 400)
    changes = {}
    if "title" in data:
        changes["title"] = members.clean_text(data["title"], "title", limit=200)
    if "starts_at" in data:
        changes["starts_at"] = _starts_at(app, data["starts_at"])
    if "places" in data:
        changes["places"] = _places(data["places"])
    changes = {name: value for name, value in changes.items() if value != trip[name]}
    history = {name: [trip[name], value] for name, value in changes.items()}
    free_before = bookings.free_places(app, trip)

    if "contacts" in data:
        old, new = contact_ids(app, trip["id"]), _contact_ids(app, data["contacts"])
        if old != new:
            history["contacts"] = [old, new]
            app.db.run("DELETE FROM trip_contacts WHERE trip_id = ?", trip["id"])
            for member_id in new:
                app.db.insert("trip_contacts", trip_id=trip["id"], member_id=member_id)
    if not history:
        return
    for name, value in changes.items():
        app.db.run(f"UPDATE trips SET {name} = ? WHERE id = ?", value, trip["id"])
    auditlog.record(app, actor, "trip_changed", trip["id"], **history)

    changed = get(app, trip["id"])
    if "starts_at" in changes:
        # Reminders are for a date: the new one gets its own.
        app.db.run("DELETE FROM reminders WHERE trip_id = ?", trip["id"])
        app.db.run("DELETE FROM mail WHERE trip_id = ? AND kind = 'reminder'", trip["id"])
        old_when = clock.show(clock.parse(trip["starts_at"]), app.config.tz)
        for row in bookings.rows(app, trip["id"]):
            notify.to_member(app, "trip_moved", changed, row["member_id"], old_when=old_when)
    bookings.settle(app, changed, free_before)
    notify.queue_due_reminders(app)


def cancel(app, actor, trip, data):
    if trip["cancelled"]:
        return
    bookings.check_open(app, trip)
    reason = data.get("reason") or ""
    reason = members.clean_text(reason, "reason", required=False, limit=1000)
    app.db.run("UPDATE trips SET cancelled = 1 WHERE id = ?", trip["id"])
    auditlog.record(app, actor, "trip_cancelled", trip["id"], reason=reason)
    for row in bookings.rows(app, trip["id"]):
        notify.to_member(app, "trip_cancelled", trip, row["member_id"],
                         reason_line=f"\n\nReason: {reason}" if reason else "")


def short_name(row):
    """'Mary O.', as members see each other."""
    words = row["name"].split()
    if row["erased"] or len(words) < 2:
        return row["name"]
    return f"{words[0]} {words[-1][0].upper()}."


def summary(app, trip, viewer):
    return {
        "id": trip["id"],
        "title": trip["title"],
        "starts_at": trip["starts_at"],
        "starts_at_local": clock.show(clock.parse(trip["starts_at"]), app.config.tz),
        "places": trip["places"],
        "places_taken": bookings.places_taken(app, trip["id"]),
        "cancelled": bool(trip["cancelled"]),
        "your_booking": bookings.status(app, trip, viewer["id"]),
    }


def _organiser_entry(row):
    entry = {"member_id": row["member_id"], "name": row["name"], "phone": row["phone"]}
    guests = json.loads(row["guests"])
    if guests:
        entry["guest_name"] = guests[0]
        entry["guest_names"] = guests
    return entry


def detail(app, trip, viewer):
    """What one trip looks like depends on who is asking."""
    result = summary(app, trip, viewer)
    if viewer["organiser"]:
        for status in ("going", "waiting"):
            result[status] = [_organiser_entry(r) for r in bookings.rows(app, trip["id"], status)]
        result["contacts"] = contact_ids(app, trip["id"])
    elif result["your_booking"]["status"] == "going":
        # Names only, never ids or phone numbers; guests are never named.
        result["going"] = []
        for row in bookings.rows(app, trip["id"], "going"):
            if row["member_id"] != viewer["id"]:
                count = len(json.loads(row["guests"]))
                suffix = "" if not count else " + guest" if count == 1 else f" + {count} guests"
                result["going"].append(short_name(row) + suffix)
    return result


def listing(app, viewer, include_past):
    """Upcoming trips, soonest first. Past ones only when asked for."""
    since = "" if include_past else clock.iso(app.clock.now())
    rows = app.db.all("SELECT * FROM trips WHERE starts_at > ? ORDER BY starts_at, id", since)
    return [summary(app, trip, viewer) for trip in rows]
