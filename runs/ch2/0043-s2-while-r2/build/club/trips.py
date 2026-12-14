"""Setting up trips and showing them."""

from . import bookings, emails
from .errors import Refused


def _view(tx, trip, viewer):
    return {
        "id": trip["id"],
        "title": trip["title"],
        "starts_at": tx.config.local(trip["starts_at"]).isoformat(),
        "places": trip["places"],
        "places_taken": bookings.places_taken(tx, trip["id"]),
        "cancelled": bool(trip["cancelled"]),
        "your_booking": bookings.describe(tx, trip["id"], viewer["id"]),
    }


def listing(tx, viewer, include_past):
    trips = tx.all(
        "SELECT * FROM trips WHERE ? OR starts_at > ? ORDER BY starts_at, id",
        include_past, tx.now,
    )
    return [_view(tx, trip, viewer) for trip in trips]


def short_name(name):
    """'Mary Jane O'Brien' -> 'Mary O.'"""
    first, *rest = name.split()
    return f"{first} {rest[-1][0].upper()}." if rest else first


def _full_entry(booking):
    entry = {key: booking[key] for key in ("member_id", "name", "phone")}
    if booking["guest_name"]:
        entry["guest_name"] = booking["guest_name"]
    return entry


def detail(tx, trip_id, viewer):
    """Organisers see everyone; members with a place see short names; others see counts."""
    trip = bookings.get_trip(tx, trip_id)
    view = _view(tx, trip, viewer)
    going = bookings.queue(tx, trip_id, "going")
    if viewer["organiser"]:
        view["going"] = [_full_entry(b) for b in going]
        view["waiting"] = [_full_entry(b) for b in bookings.queue(tx, trip_id, "waiting")]
    elif any(b["member_id"] == viewer["id"] for b in going):
        view["going"] = [
            {"name": short_name(name)}
            for b in going if b["member_id"] != viewer["id"]
            for name in (b["name"], b["guest_name"]) if name
        ]
    return view


def _check_in_future(tx, starts_at):
    if starts_at <= tx.now:
        raise Refused(400, "The trip must start in the future.")


def create(tx, title, starts_at, places):
    _check_in_future(tx, starts_at)
    return tx.run(
        "INSERT INTO trips (title, starts_at, places) VALUES (?, ?, ?)", title, starts_at, places
    ).lastrowid


def _everyone_on(tx, trip_id):
    return bookings.queue(tx, trip_id, "going") + bookings.queue(tx, trip_id, "waiting")


def update(tx, trip_id, changes):
    """Apply any of title, starts_at and places. Nobody loses a place if places shrink."""
    before = bookings.get_trip(tx, trip_id)
    if before["cancelled"]:
        raise Refused(409, "This trip has been cancelled.")
    after = {**dict(before), **changes}
    moved = after["starts_at"] != before["starts_at"]
    started = tx.now >= before["starts_at"]
    if started and (moved or after["places"] != before["places"]):
        raise Refused(409, "This trip has started; only its title can be corrected.")
    if moved:
        _check_in_future(tx, after["starts_at"])
    people = _everyone_on(tx, trip_id)
    with bookings.freeing_places(tx, trip_id):
        tx.run(
            "UPDATE trips SET title = ?, starts_at = ?, places = ? WHERE id = ?",
            after["title"], after["starts_at"], after["places"], trip_id,
        )
        if not started and (moved or after["title"] != before["title"]):
            for person in people:
                emails.changed(tx, person, before, after)
        if moved and tx.now >= tx.config.reminder_due(after["starts_at"]):
            # Already reminded and the new reminder time has gone: the change email will do.
            tx.run(
                "UPDATE bookings SET reminded_for = ? "
                "WHERE trip_id = ? AND reminded_for IS NOT NULL",
                after["starts_at"], trip_id,
            )


def cancel(tx, trip_id):
    trip = bookings.get_trip(tx, trip_id)
    if trip["cancelled"]:
        raise Refused(409, "This trip is already cancelled.")
    if tx.now >= trip["starts_at"]:
        raise Refused(409, "This trip has already started.")
    tx.run("UPDATE trips SET cancelled = 1 WHERE id = ?", trip_id)
    for person in _everyone_on(tx, trip_id):
        emails.cancelled(tx, person, trip)
