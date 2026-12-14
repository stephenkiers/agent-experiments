"""Creating, changing, cancelling and showing trips."""

import json

from . import clock as times
from . import fields, places, timers
from .errors import Refused


def find(service, trip_id):
    trip = service.db.one("SELECT * FROM trips WHERE id = ?", trip_id)
    if trip is None:
        raise Refused(404, "We could not find that trip.")
    return trip


def _starts_at(service, body):
    """A time without an offset means club time."""
    try:
        return times.parse(body["starts_at"], service.config.zone)
    except (KeyError, TypeError, ValueError):
        raise Refused(400, "Please give the start date and time of the trip.") from None


def _title(body):
    return fields.text(body, "title", "title")


def _places(body):
    return fields.whole_number(body.get("places"), "number of places")


def create(service, actor, body, now):
    trip_id = service.db.run("INSERT INTO trips (title, starts_at, places) VALUES (?, ?, ?)",
                             _title(body), _starts_at(service, body), _places(body))
    service.db.run("INSERT INTO contacts (trip_id, member_id) VALUES (?, ?)",
                   trip_id, actor["id"])
    service.record(now, actor, "created a trip", trip_id=trip_id)
    timers.refresh(service, trip_id, now)
    return trip_id


def change(service, actor, trip_id, body, now):
    trip = find(service, trip_id)
    if trip["cancelled"]:
        raise Refused(409, "A cancelled trip cannot be changed any more.")
    title = _title(body) if "title" in body else trip["title"]
    starts_at = _starts_at(service, body) if "starts_at" in body else trip["starts_at"]
    total = _places(body) if "places" in body else trip["places"]

    db = service.db
    if "contacts" in body:
        _set_contacts(service, trip_id, body["contacts"])
    db.run("UPDATE trips SET title = ?, starts_at = ?, places = ? WHERE id = ?",
           title, starts_at, total, trip_id)
    if total > trip["places"]:
        places.places_freed(db, trip_id)
    if starts_at != trip["starts_at"]:
        db.run("UPDATE trips SET alerted = 0 WHERE id = ?", trip_id)
        # Remind people again only if the new date's reminder is still to come.
        if timers.reminder_time(service, starts_at) > now:
            db.run("DELETE FROM reminders WHERE trip_id = ?", trip_id)

    trip_now = find(service, trip_id)
    if (title, starts_at) != (trip["title"], trip["starts_at"]) and now < starts_at:
        for member in _people(service, trip_id):
            service.queue_mail("trip_changed", member, now, trip_now)
    service.record(now, actor, "changed a trip", trip_id=trip_id)
    timers.refresh(service, trip_id, now)


def _set_contacts(service, trip_id, chosen):
    if not isinstance(chosen, list):
        raise Refused(400, "Please choose the trip contacts from the organisers.")
    for member_id in chosen:
        if type(member_id) is not int or not service.db.one(
                "SELECT 1 FROM members WHERE id = ? AND organiser = 1 AND active = 1",
                member_id if abs(member_id) < 2**62 else 0):
            raise Refused(400, "Only current organisers can be contacts for a trip.")
    service.db.run("DELETE FROM contacts WHERE trip_id = ?", trip_id)
    for member_id in dict.fromkeys(chosen):
        service.db.run("INSERT INTO contacts (trip_id, member_id) VALUES (?, ?)",
                       trip_id, member_id)


def cancel(service, actor, trip_id, now):
    if find(service, trip_id)["cancelled"]:
        return
    service.db.run("UPDATE trips SET cancelled = 1 WHERE id = ?", trip_id)
    service.db.run("UPDATE bookings SET offer = NULL, offer_expires = NULL, told = 0 "
                   "WHERE trip_id = ?", trip_id)
    trip = find(service, trip_id)
    for member in _people(service, trip_id):
        service.queue_mail("trip_cancelled", member, now, trip)
    service.record(now, actor, "cancelled a trip", trip_id=trip_id)


def _people(service, trip_id):
    """Every current member signed up or waiting."""
    return service.db.all(
        "SELECT m.* FROM bookings b JOIN members m ON m.id = b.member_id "
        "WHERE b.trip_id = ? AND m.active = 1 ORDER BY b.id", trip_id)


def summary(service, trip):
    return {
        "id": trip["id"],
        "title": trip["title"],
        "starts_at": service.iso(trip["starts_at"]),
        "places": trip["places"],
        "places_taken": places.places_taken(service.db, trip["id"]),
        "cancelled": bool(trip["cancelled"]),
    }


def listing(service, now, include_past):
    """Soonest first. Trips that have started are left out unless asked for."""
    after = -1 if include_past else now
    return [summary(service, trip) for trip in service.db.all(
        "SELECT * FROM trips WHERE starts_at > ? ORDER BY starts_at, id", after)]


def short_name(name):
    """'Mary Jane Oliver' -> 'Mary O.'"""
    words = name.split()
    return name if len(words) < 2 else f"{words[0]} {words[-1][0].upper()}."


def detail(service, viewer, trip_id, now):
    """What the viewer may see: organisers everything, members very little of others."""
    trip = find(service, trip_id)
    result = summary(service, trip)
    going = _entries(service, trip_id, "going")
    waiting = _entries(service, trip_id, "waiting")

    me = {"status": "none"}
    for index, (booking, member) in enumerate(waiting, start=1):
        if member["id"] == viewer["id"]:
            me = ({"status": "offered"} if places.has_offer(service.db, trip, booking, now)
                  else {"status": "waiting", "position": index})
    if any(member["id"] == viewer["id"] for _, member in going):
        me = {"status": "going"}
    result["me"] = me

    if viewer["organiser"]:
        result["going"] = [_full_entry(b, m) for b, m in going]
        result["waiting"] = [_full_entry(b, m) for b, m in waiting]
        result["contacts"] = [c["id"] for c in service.trip_contacts(trip_id)]
    elif me["status"] == "going":
        result["going"] = [{"name": short_name(m["name"])}
                           for _, m in going if m["id"] != viewer["id"]]
    return result


def _entries(service, trip_id, status):
    return [(b, places.member_of(service.db, b))
            for b in places.bookings(service.db, trip_id, status)]


def _full_entry(booking, member):
    entry = {"member_id": member["id"], "name": member["name"], "phone": member["phone"]}
    guests = json.loads(booking["guests"])
    if guests:
        entry["guest_name"] = ", ".join(guests)
    return entry
