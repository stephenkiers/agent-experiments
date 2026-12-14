"""Creating, changing, cancelling and showing trips."""

from . import bookings, clock, messages
from .errors import bad_request, not_found
from .members import clean_text

MOST_PLACES = 10000


def find(tx, trip_id):
    trip = tx.one("SELECT * FROM trips WHERE id = ?", trip_id)
    if trip is None:
        raise not_found("There is no such trip.")
    return trip


def _start_time(tx, value):
    try:
        starts_at = clock.parse(value)
        if starts_at >= clock.parse("9000-01-01T00:00:00Z"):
            raise ValueError
    except (AttributeError, TypeError, ValueError, OverflowError):
        raise bad_request("starts_at must be a time such as 2027-05-01T08:00:00Z.")
    if starts_at <= tx.now:
        raise bad_request("The start time has already passed.")
    return starts_at


def _places(value):
    if type(value) is not int or not 1 <= value <= MOST_PLACES:
        raise bad_request("places must be a whole number from 1 to %d." % MOST_PLACES)
    return value


def _contacts(tx, value):
    if not isinstance(value, list) or not all(type(v) is int for v in value):
        raise bad_request("contacts must be a list of organisers' member ids.")
    organisers = {row["id"] for row in tx.all(
        "SELECT id FROM members WHERE active AND organiser")}
    if not set(value) <= organisers:
        raise bad_request("Only current organisers can be contacts.")
    return sorted(set(value))


def create(tx, data, organiser):
    title = clean_text(data.get("title"), "title")
    starts_at = _start_time(tx, data.get("starts_at"))
    places = _places(data.get("places"))
    trip_id = tx.run(
        "INSERT INTO trips (title, starts_at, places) VALUES (?, ?, ?)",
        title, starts_at, places).lastrowid
    tx.run("INSERT INTO contacts (trip_id, member_id) VALUES (?, ?)", trip_id, organiser["id"])
    return trip_id


def change(tx, trip_id, data):
    trip = find(tx, trip_id)
    bookings.require_open(tx, trip)
    title = clean_text(data["title"], "title") if "title" in data else trip["title"]
    starts_at = (_start_time(tx, data["starts_at"])
                 if "starts_at" in data and not _same_time(data["starts_at"], trip["starts_at"])
                 else trip["starts_at"])
    places = _places(data["places"]) if "places" in data else trip["places"]
    contacts = _contacts(tx, data["contacts"]) if "contacts" in data else None

    free_before = bookings.free_places(tx, trip)
    tx.run("UPDATE trips SET title = ?, starts_at = ?, places = ? WHERE id = ?",
           title, starts_at, places, trip_id)
    if contacts is not None:
        tx.run("DELETE FROM contacts WHERE trip_id = ?", trip_id)
        for member_id in contacts:
            tx.run("INSERT INTO contacts (trip_id, member_id) VALUES (?, ?)", trip_id, member_id)
    changed = find(tx, trip_id)

    if starts_at != trip["starts_at"]:
        # Everyone is due a fresh reminder, and unsent ones now give the wrong time.
        tx.run("DELETE FROM reminders WHERE trip_id = ?", trip_id)
        tx.run("DELETE FROM mail WHERE kind = 'reminder' AND trip_id = ?", trip_id)
        for booking in bookings.of_trip(tx, trip_id):
            messages.time_changed(tx, booking, changed, trip["starts_at"])
    bookings.places_changed(tx, changed, free_before)


def _same_time(value, seconds):
    """A screen may send the start time back unchanged, even once it is in the past."""
    try:
        return clock.parse(value) == seconds
    except (AttributeError, TypeError, ValueError, OverflowError):
        return False


def cancel(tx, trip_id):
    trip = find(tx, trip_id)
    if trip["cancelled"]:
        return
    bookings.require_open(tx, trip)
    tx.run("UPDATE trips SET cancelled = 1 WHERE id = ?", trip_id)
    # Unsent news about places and reminders is out of date now.
    tx.run("DELETE FROM mail WHERE trip_id = ?"
           " AND kind IN ('reminder', 'offer', 'place', 'empty-place')", trip_id)
    for booking in bookings.of_trip(tx, trip_id):
        if booking["active"]:
            messages.cancelled(tx, booking, trip)


def listing(tx, viewer, include_past):
    rows = tx.all(
        "SELECT * FROM trips WHERE ? OR starts_at > ? ORDER BY starts_at, id",
        include_past, tx.now)
    return [summary(tx, trip, viewer) for trip in rows]


def summary(tx, trip, viewer):
    mine = bookings.status(tx, trip["id"], viewer["id"])
    booking = bookings.get(tx, trip["id"], viewer["id"])
    if booking:
        mine["guest_names"] = bookings.guests_of(booking)
    return {
        "id": trip["id"],
        "title": trip["title"],
        "starts_at": clock.iso(trip["starts_at"]),
        "places": trip["places"],
        "places_taken": bookings.places_taken(tx, trip["id"]),
        "cancelled": bool(trip["cancelled"]),
        "you": mine,
    }


def detail(tx, trip_id, viewer):
    """One trip. What the viewer learns about other people depends on who they are."""
    trip = find(tx, trip_id)
    result = summary(tx, trip, viewer)
    everyone = bookings.of_trip(tx, trip_id)
    going = [b for b in everyone if b["going"]]
    if viewer["organiser"]:
        result["going"] = [_for_organiser(b) for b in going]
        result["waiting"] = [_for_organiser(b) for b in everyone if not b["going"]]
        result["contacts"] = [row["member_id"] for row in tx.all(
            "SELECT member_id FROM contacts WHERE trip_id = ? ORDER BY member_id", trip_id)]
    elif result["you"]["status"] == "going":
        result["going"] = [
            {"name": short_name(name)}
            for b in going for name in [b["name"]] + bookings.guests_of(b)
        ]
    return result


def _for_organiser(booking):
    person = {key: booking[key] for key in ("member_id", "name", "phone")}
    guests = bookings.guests_of(booking)
    if guests:
        person["guest_name"] = guests[0]
        person["guest_names"] = guests
    return person


def short_name(name):
    """"Mary Olive Osei" becomes "Mary O.": members never see each other's full names."""
    parts = name.split()
    if len(parts) < 2:
        return name
    return "%s %s." % (parts[0], parts[-1][0].upper())
