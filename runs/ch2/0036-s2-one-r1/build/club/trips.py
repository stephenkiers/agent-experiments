"""Setting trips up, changing them, and showing them."""

from datetime import timedelta

from . import bookings, clock, fields, messages, timed
from .errors import Refused

MOST_PLACES = 10_000


def find(unit, trip_id):
    trip = unit.one("SELECT * FROM trips WHERE id = ?", trip_id)
    if not trip:
        raise Refused("There is no such trip.", 404)
    return trip


def _contact_ids(unit, value):
    if not isinstance(value, list):
        raise Refused("'contacts' must be a list of organisers' member ids.", 400)
    ids = {fields.whole_number(item, "contacts") for item in value}
    for member_id in ids:
        if not unit.one(
            "SELECT 1 FROM members WHERE id = ? AND organiser AND active", member_id
        ):
            raise Refused(f"Member {member_id} is not an organiser.", 400)
    return ids


def _set_contacts(unit, trip_id, ids):
    unit.run("DELETE FROM contacts WHERE trip_id = ?", trip_id)
    for member_id in ids:
        unit.run("INSERT INTO contacts (trip_id, member_id) VALUES (?, ?)", trip_id, member_id)


def create(unit, organiser, data):
    title = fields.text(data, "title")
    starts_at = fields.future_time(unit, data, "starts_at")
    places = fields.whole_number(data.get("places"), "places", highest=MOST_PLACES)
    contacts = (
        _contact_ids(unit, data["contacts"]) if "contacts" in data else {organiser["id"]}
    )
    trip_id = unit.run(
        "INSERT INTO trips (title, starts_at, places) VALUES (?, ?, ?)", title, starts_at, places
    ).lastrowid
    _set_contacts(unit, trip_id, contacts)
    return trip_id


def change(unit, trip_id, data):
    old = find(unit, trip_id)
    title = fields.text(data, "title") if "title" in data else old["title"]
    starts_at, places = old["starts_at"], old["places"]
    started = old["starts_at"] <= clock.stamp(unit.now)
    if ("starts_at" in data or "places" in data) and (old["cancelled"] or started):
        raise Refused("The time and places of a cancelled or past trip cannot be changed.")
    if "starts_at" in data:
        starts_at = fields.future_time(unit, data, "starts_at")
    if "places" in data:
        places = fields.whole_number(data["places"], "places", highest=MOST_PLACES)
    if "contacts" in data:
        _set_contacts(unit, trip_id, _contact_ids(unit, data["contacts"]))

    free_before = bookings.free_places(unit, old)
    unit.run(
        "UPDATE trips SET title = ?, starts_at = ?, places = ? WHERE id = ?",
        title, starts_at, places, trip_id,
    )
    if old["cancelled"] or started:
        return
    new = find(unit, trip_id)
    if starts_at != old["starts_at"]:
        _reschedule_timed_mail(unit, new)
    if (title, starts_at) != (old["title"], old["starts_at"]):
        for status in ("going", "waiting"):
            for member in bookings.in_status(unit, trip_id, status):
                messages.trip_changed(unit, member, new, old)
    bookings.places_may_have_freed(unit, trip_id, free_before)


def _reschedule_timed_mail(unit, trip):
    """Send the reminder and empty-place check again if their new times are still
    ahead. If already past, the "trip changed" email has said what's needed."""
    starts = clock.parse(trip["starts_at"])
    if timed.reminder_due(unit.config, starts) > unit.now:
        unit.run("DELETE FROM reminders WHERE trip_id = ?", trip["id"])
    if starts - timedelta(hours=unit.config.empty_place_alert_hours) > unit.now:
        unit.run("UPDATE trips SET alert_done = 0 WHERE id = ?", trip["id"])


def cancel(unit, trip_id):
    trip = find(unit, trip_id)
    if trip["cancelled"]:
        return
    if trip["starts_at"] <= clock.stamp(unit.now):
        raise Refused("This trip has already started.")
    unit.run("UPDATE trips SET cancelled = 1 WHERE id = ?", trip_id)
    for status in ("going", "waiting"):
        for member in bookings.in_status(unit, trip_id, status):
            messages.cancelled(unit, member, trip)


def short_name(name):
    """ "Mary O'Brien" -> "Mary O." so members never see each other's full names."""
    first, *rest = name.split()
    return f"{first} {rest[-1][0].upper()}." if rest else first


def _summary(unit, trip, viewer):
    mine = bookings.get(unit, trip["id"], viewer["id"])
    return {
        "id": trip["id"],
        "title": trip["title"],
        "starts_at": trip["starts_at"],
        "places": trip["places"],
        "places_taken": bookings.places_taken(unit, trip["id"]),
        "cancelled": bool(trip["cancelled"]),
        "my_booking": mine and {
            **bookings.status_of(unit, mine), "guest_name": mine["guest_name"]
        },
    }


def listing(unit, viewer, include_past):
    since = "" if include_past else clock.stamp(unit.now)
    rows = unit.all("SELECT * FROM trips WHERE starts_at > ? ORDER BY starts_at, id", since)
    return [_summary(unit, trip, viewer) for trip in rows]


def detail(unit, trip_id, viewer):
    trip = find(unit, trip_id)
    result = _summary(unit, trip, viewer)
    if viewer["organiser"]:
        for status in ("going", "waiting"):
            result[status] = [
                {key: b[key] for key in ("member_id", "name", "phone", "guest_name")}
                for b in bookings.in_status(unit, trip_id, status)
            ]
        result["contacts"] = [
            row["member_id"]
            for row in unit.all(
                "SELECT member_id FROM contacts WHERE trip_id = ? ORDER BY member_id", trip_id
            )
        ]
    elif result["my_booking"] and result["my_booking"]["status"] == "going":
        names = []
        for b in bookings.in_status(unit, trip_id, "going"):
            if b["member_id"] == viewer["id"]:
                continue
            names.append(short_name(b["name"]))
            if b["guest_name"]:
                names.append(short_name(b["guest_name"]))
        result["going"] = [{"name": name} for name in names]
    return result
