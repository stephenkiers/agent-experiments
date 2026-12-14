"""Creating, changing, cancelling and showing trips."""

from . import bookings
from .clock import parse_iso, to_iso
from .core import ApiError, clean_text

HOUR = 3600


def get(app, trip_id):
    trip = None
    if 0 < trip_id < 2**62:
        trip = app.one("SELECT * FROM trips WHERE id = ?", trip_id)
    if trip is None:
        raise ApiError(404, "no such trip")
    return trip


def _title(value):
    return clean_text(value, "title", 150)


def _places(value):
    if type(value) is not int or not 1 <= value <= 10000:
        raise ApiError(400, "places must be a whole number, at least 1")
    return value


def _future_time(app, value):
    try:
        starts_at = parse_iso(value)
    except (AttributeError, ValueError, OverflowError):
        raise ApiError(400, "starts_at must be a time like 2027-05-01T08:00:00Z")
    if starts_at <= app.clock.now():
        raise ApiError(400, "starts_at must be in the future")
    return starts_at


def _contacts(app, value):
    if not isinstance(value, list) or not all(type(i) is int and 0 < i < 2**62 for i in value):
        raise ApiError(400, "contacts must be a list of organiser ids")
    for member_id in value:
        if not app.one("SELECT 1 FROM members WHERE id = ? AND active = 1 AND organiser = 1",
                       member_id):
            raise ApiError(400, f"member {member_id} is not an organiser")
    return sorted(set(value))


def _contact_ids(app, trip_id):
    return [r["member_id"] for r in app.all(
        "SELECT member_id FROM contacts WHERE trip_id = ? ORDER BY member_id", trip_id)]


def _set_contacts(app, trip_id, ids):
    app.run("DELETE FROM contacts WHERE trip_id = ?", trip_id)
    for member_id in ids:
        app.run("INSERT INTO contacts VALUES (?, ?)", trip_id, member_id)


def create(app, actor, data):
    title, places = _title(data.get("title")), _places(data.get("places"))
    starts_at = _future_time(app, data.get("starts_at"))
    contacts = _contacts(app, data["contacts"]) if "contacts" in data else [actor["id"]]
    trip_id = app.run("INSERT INTO trips (title, starts_at, places) VALUES (?, ?, ?)",
                      title, starts_at, places).lastrowid
    _set_contacts(app, trip_id, contacts)
    app.record("trip_created", actor, trip_id, title=title, places=places,
               starts_at=to_iso(starts_at))
    return trip_id


def _require_editable(app, trip):
    if app.clock.now() >= trip["starts_at"]:
        raise ApiError(409, "this trip has already started")
    if trip["cancelled"]:
        raise ApiError(409, "this trip has been cancelled; create a new one")


def _everyone_on(app, trip_id):
    return [b["member_id"] for status in ("going", "waiting")
            for b in bookings.bookings_for(app, trip_id, status)]


def update(app, actor, trip_id, data):
    trip = get(app, trip_id)
    _require_editable(app, trip)
    unknown = set(data) - {"title", "starts_at", "places", "contacts"}
    if unknown:
        raise ApiError(400, f"cannot change: {', '.join(sorted(unknown))}")
    title = _title(data["title"]) if "title" in data else trip["title"]
    places = _places(data["places"]) if "places" in data else trip["places"]
    starts_at = trip["starts_at"]
    if "starts_at" in data:
        starts_at = _future_time(app, data["starts_at"])

    changes = {}
    if "contacts" in data:
        contacts, before = _contacts(app, data["contacts"]), _contact_ids(app, trip_id)
        if contacts != before:
            _set_contacts(app, trip_id, contacts)
            changes["contacts"] = {"from": before, "to": contacts}
    if title != trip["title"]:
        changes["title"] = {"from": trip["title"], "to": title}
    if places != trip["places"]:
        changes["places"] = {"from": trip["places"], "to": places}
    if starts_at != trip["starts_at"]:
        changes["starts_at"] = {"from": to_iso(trip["starts_at"]), "to": to_iso(starts_at)}
    if not changes:
        return

    app.run("UPDATE trips SET title = ?, places = ?, starts_at = ? WHERE id = ?",
            title, places, starts_at, trip_id)
    app.record("trip_changed", actor, trip_id, **changes)
    new = get(app, trip_id)
    if starts_at != trip["starts_at"]:
        # A held offer must still end before the new late window.
        app.run("UPDATE bookings SET offer_expires = MIN(offer_expires, ?)"
                " WHERE trip_id = ? AND offer_expires IS NOT NULL",
                bookings.late_from(app, new), trip_id)
        for member_id in _everyone_on(app, trip_id):
            bookings.mail_member(app, "time_changed", new, member_id,
                                 old_when=app.clock.local_long(trip["starts_at"]))
    bookings.settle(app, new)


def cancel(app, actor, trip_id):
    trip = get(app, trip_id)
    if trip["cancelled"]:
        return
    _require_editable(app, trip)
    app.run("UPDATE trips SET cancelled = 1 WHERE id = ?", trip_id)
    app.run("UPDATE bookings SET offer_expires = NULL WHERE trip_id = ?", trip_id)
    app.record("trip_cancelled", actor, trip_id)
    for member_id in _everyone_on(app, trip_id):
        bookings.mail_member(app, "cancelled", trip, member_id)


# --- what people see ---

def short_name(name):
    """'Mary O.' - all that other members are shown."""
    if "@" in name:  # the first organiser, until their name is filled in
        return "A member"
    words = name.split()
    return words[0] if len(words) == 1 else f"{words[0]} {words[-1][0].upper()}."


def _person(booking, offered_until):
    person = {"member_id": booking["member_id"], "name": booking["name"],
              "phone": booking["phone"]}
    if booking["guest_name"] is not None:
        person["guest_name"] = booking["guest_name"]
    if booking["offer_expires"] is not None:
        person["offer_expires_at"] = offered_until(booking["offer_expires"])
    return person


def view(app, viewer, trip, full=False):
    """A trip as `viewer` may see it; `full` adds the lists of people."""
    result = {
        "id": trip["id"],
        "title": trip["title"],
        "starts_at": to_iso(trip["starts_at"]),
        "starts_at_local": app.clock.local_short(trip["starts_at"]),
        "places": trip["places"],
        "places_taken": bookings.places_taken(app, trip["id"]),
        "cancelled": bool(trip["cancelled"]),
        "you": bookings.status_of(app, trip["id"], viewer["id"]),
    }
    mine = bookings.find(app, trip["id"], viewer["id"])
    if mine is not None and mine["guest_name"] is not None:
        result["you"]["guest_name"] = mine["guest_name"]
    if viewer["organiser"]:
        result["contacts"] = _contact_ids(app, trip["id"])
    if not full:
        return result
    going = bookings.bookings_for(app, trip["id"], "going")
    if viewer["organiser"]:
        result["going"] = [_person(b, app.clock.local_short) for b in going]
        result["waiting"] = [_person(b, app.clock.local_short)
                             for b in bookings.bookings_for(app, trip["id"], "waiting")]
    elif mine is not None and mine["status"] == "going":
        result["going"] = [
            {"name": short_name(b["name"]) + (" + guest" if b["guest_name"] is not None else "")}
            for b in going if b["member_id"] != viewer["id"]]
    return result


def listing(app, viewer, include_past):
    since = -1 if include_past else app.clock.now()
    trips = app.all("SELECT * FROM trips WHERE starts_at > ? ORDER BY starts_at, id", since)
    return [view(app, viewer, trip) for trip in trips]
