"""Setting trips up, changing them, and what each person may see of them."""

from . import bookings, clock, messages, validate
from .errors import Refused

MOST_PLACES = 10_000


def get(work, trip_id):
    trip = work.one("SELECT * FROM trips WHERE id = ?", trip_id)
    if trip is None:
        raise Refused(404, "No such trip")
    return trip


def has_started(work, trip):
    return clock.from_stored(trip["starts_at"]) <= work.now


def add(work, actor, body):
    title = validate.text(body.get("title"), "title")
    starts_at = validate.future_time(work, body.get("starts_at"), "starts_at")
    places = validate.whole_number(body.get("places"), "places", 1, MOST_PLACES)
    contacts = _contact_ids(work, body["contacts"]) if "contacts" in body else [actor["id"]]
    trip_id = work.run("INSERT INTO trips (title, starts_at, places) VALUES (?, ?, ?)",
                       title, starts_at, places).lastrowid
    _set_contacts(work, trip_id, contacts)
    return trip_id


def update(work, trip_id, body):
    old = get(work, trip_id)
    if old["cancelled"]:
        raise Refused(409, "This trip is cancelled; create a new one instead")
    new = dict(old)
    if "title" in body:
        new["title"] = validate.text(body["title"], "title")
    if "starts_at" in body:
        new["starts_at"] = validate.future_time(work, body["starts_at"], "starts_at")
    if "places" in body:
        new["places"] = validate.whole_number(body["places"], "places", 1, MOST_PLACES)
    moved = new["starts_at"] != old["starts_at"]
    if has_started(work, old) and (moved or new["places"] != old["places"]):
        raise Refused(409, "This trip has started; its time and places cannot change")
    if "contacts" in body:
        _set_contacts(work, trip_id, _contact_ids(work, body["contacts"]))
    work.run("UPDATE trips SET title = ?, starts_at = ?, places = ? WHERE id = ?",
             new["title"], new["starts_at"], new["places"], trip_id)

    if has_started(work, new):
        return
    if moved or new["title"] != old["title"]:
        for booking in bookings.on_trip(work, trip_id):
            messages.trip_changed(work, booking, new, old)
    # Fewer places removes nobody.  More places, or a later date, may let people in.
    if new["places"] > old["places"]:
        bookings.fill_places(work, trip_id)
    elif moved and not bookings.is_late(work, new):
        bookings.fill_places(work, trip_id)


def cancel(work, trip_id):
    trip = get(work, trip_id)
    if trip["cancelled"]:
        return
    if has_started(work, trip):
        raise Refused(409, "This trip has already started")
    work.run("UPDATE trips SET cancelled = 1 WHERE id = ?", trip_id)
    for booking in bookings.on_trip(work, trip_id):
        messages.trip_cancelled(work, booking, trip)


def listing(work, viewer, include_past=False):
    rows = work.all("SELECT * FROM trips WHERE ? OR starts_at > ? ORDER BY starts_at, id",
                    include_past, clock.stored(work.now))
    return [_summary(work, viewer, trip) for trip in rows]


def view(work, viewer, trip_id):
    """One trip.  Organisers see everyone in full.  A member with a place sees
    who else is going by first name and initial.  Others see only numbers."""
    trip = get(work, trip_id)
    result = _summary(work, viewer, trip)
    on_trip = bookings.on_trip(work, trip_id)
    going = [b for b in on_trip if b["status"] == "going"]
    if viewer["organiser"]:
        result["going"] = [_full_details(b) for b in going]
        result["waiting"] = [_full_details(b) for b in on_trip if b["status"] == "waiting"]
    elif any(b["id"] == viewer["id"] for b in going):
        result["going"] = [messages.short_name(name)
                           for b in going if b["id"] != viewer["id"]
                           for name in (b["name"], b["guest_name"]) if name]
    return result


def _summary(work, viewer, trip):
    local = clock.from_stored(trip["starts_at"]).astimezone(work.config.zone)
    contacts = work.all("SELECT member_id FROM contacts WHERE trip_id = ? ORDER BY member_id",
                        trip["id"])
    return {
        "id": trip["id"],
        "title": trip["title"],
        "starts_at": trip["starts_at"],
        "starts_at_local": local.isoformat(),
        "places": trip["places"],
        "places_taken": bookings.places_taken(work, trip["id"]),
        "cancelled": bool(trip["cancelled"]),
        "contacts": [c["member_id"] for c in contacts],
        "my_booking": bookings.describe(work, trip["id"], viewer["id"]),
    }


def _full_details(booking):
    person = {"member_id": booking["id"], "name": booking["name"], "phone": booking["phone"]}
    if booking["guest_name"]:
        person["guest_name"] = booking["guest_name"]
    return person


def _contact_ids(work, value):
    organisers = {r["id"] for r in work.all("SELECT id FROM members WHERE organiser AND active")}
    if (not isinstance(value, list) or not value
            or not all(type(item) is int and item in organisers for item in value)):
        raise Refused(400, "'contacts' must be a list of organisers' member ids")
    return sorted(set(value))


def _set_contacts(work, trip_id, member_ids):
    work.run("DELETE FROM contacts WHERE trip_id = ?", trip_id)
    for member_id in member_ids:
        work.run("INSERT INTO contacts (trip_id, member_id) VALUES (?, ?)", trip_id, member_id)
