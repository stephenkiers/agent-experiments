"""Creating, changing, cancelling and showing trips."""
import json

from . import bookings, clock, notices, validate
from .errors import Refused, conflict, not_found


def find(ctx, trip_id):
    row = ctx.db.execute("SELECT * FROM trips WHERE id = ?", (trip_id,)).fetchone()
    if row is None:
        raise not_found("trip")
    return row


def _future_start(ctx, value):
    try:
        starts_at = clock.parse(value)
    except ValueError:
        raise Refused("Please give the start time like 2027-05-01T08:00:00Z.")
    if starts_at <= ctx.now:
        raise Refused("The start time must be in the future.")
    return starts_at


def _places(value):
    return validate.whole_number(value, "the number of places", highest=10000)


def create(ctx, data, creator):
    trip_id = ctx.db.execute(
        "INSERT INTO trips (title, starts_at, places) VALUES (?, ?, ?)",
        (
            validate.text(data.get("title"), "a title"),
            _future_start(ctx, data.get("starts_at")),
            _places(data.get("places")),
        ),
    ).lastrowid
    ctx.db.execute("INSERT INTO trip_contacts VALUES (?, ?)", (trip_id, creator["id"]))
    return trip_id


def _set_contacts(ctx, trip_id, ids):
    if not isinstance(ids, list):
        raise Refused("contacts must be a list of organisers' ids.")
    organisers = {
        row["id"]
        for row in ctx.db.execute("SELECT id FROM members WHERE organiser = 1 AND active = 1")
    }
    for member_id in ids:
        if validate.whole_number(member_id, "each contact") not in organisers:
            raise Refused("Only current organisers can be contacts for a trip.")
    ctx.db.execute("DELETE FROM trip_contacts WHERE trip_id = ?", (trip_id,))
    ctx.db.executemany(
        "INSERT INTO trip_contacts VALUES (?, ?)", [(trip_id, i) for i in set(ids)]
    )


def change(ctx, trip_id, data):
    trip = find(ctx, trip_id)
    bookings.check_open(ctx, trip)
    free_before = bookings.free_places(ctx, trip)

    updates = {}
    if "title" in data:
        updates["title"] = validate.text(data["title"], "a title")
    if "places" in data:
        updates["places"] = _places(data["places"])
    if "starts_at" in data:
        try:
            unchanged = clock.parse(data["starts_at"]) == trip["starts_at"]
        except ValueError:
            unchanged = False
        if not unchanged:
            updates["starts_at"] = _future_start(ctx, data["starts_at"])
            updates["time_version"] = trip["time_version"] + 1
    for column, value in updates.items():  # column names are the fixed ones above
        ctx.db.execute(f"UPDATE trips SET {column} = ? WHERE id = ?", (value, trip_id))
    if "contacts" in data:
        _set_contacts(ctx, trip_id, data["contacts"])

    new = find(ctx, trip_id)
    if "starts_at" in updates:
        for status in ("going", "waiting"):
            for booking in bookings.of_trip(ctx, trip_id, status):
                notices.time_changed(ctx, new, booking, trip["starts_at"])
    bookings.settle(ctx, new, free_before)


def cancel(ctx, trip_id):
    trip = find(ctx, trip_id)
    if trip["cancelled"]:
        return
    bookings.check_open(ctx, trip)
    ctx.db.execute("UPDATE trips SET cancelled = 1 WHERE id = ?", (trip_id,))
    for status in ("going", "waiting"):
        for booking in bookings.of_trip(ctx, trip_id, status):
            notices.cancelled(ctx, trip, booking)


def short_name(name):
    """"Mary Olsen" -> "Mary O.". Never shows an email address."""
    parts = name.split("@")[0].split() if "@" in name else name.split()
    if len(parts) < 2:
        return parts[0] if parts else ""
    return f"{parts[0]} {parts[-1][0].upper()}."


def summary(ctx, trip, viewer):
    """What anyone logged in sees."""
    mine = bookings.standing(ctx, trip["id"], viewer["id"])
    booking = bookings.find(ctx, trip["id"], viewer["id"])
    result = {
        "id": trip["id"],
        "title": trip["title"],
        "starts_at": clock.iso(trip["starts_at"]),
        "places": trip["places"],
        "places_taken": bookings.places_taken(ctx, trip["id"]),
        "cancelled": bool(trip["cancelled"]),
        "my_status": mine["status"],
        "my_guests": json.loads(booking["guests"]) if booking else [],
    }
    if "position" in mine:
        result["my_position"] = mine["position"]
    return result


def _for_organiser(booking):
    guests = json.loads(booking["guests"])
    return {
        "member_id": booking["member_id"],
        "name": booking["name"],
        "phone": booking["phone"],
        "guest_name": guests[0] if guests else None,
        "guest_names": guests,
    }


def detail(ctx, trip_id, viewer):
    trip = find(ctx, trip_id)
    result = summary(ctx, trip, viewer)
    going = bookings.of_trip(ctx, trip_id, "going")
    if viewer["organiser"]:
        result["going"] = [_for_organiser(b) for b in going]
        result["waiting"] = [_for_organiser(b) for b in bookings.of_trip(ctx, trip_id, "waiting")]
        result["contacts"] = [
            row["member_id"]
            for row in ctx.db.execute(
                "SELECT member_id FROM trip_contacts WHERE trip_id = ? ORDER BY member_id",
                (trip_id,),
            )
        ]
    elif result["my_status"] == "going":
        # Names only: phone numbers must not get around.
        result["going"] = [
            {"name": short_name(name)}
            for b in going
            for name in (b["name"], *json.loads(b["guests"]))
        ]
    return result


def listing(ctx, viewer, include_past):
    rows = ctx.db.execute(
        "SELECT * FROM trips WHERE ? OR starts_at > ? ORDER BY starts_at, id",
        (include_past, ctx.now),
    ).fetchall()
    return [summary(ctx, trip, viewer) for trip in rows]
