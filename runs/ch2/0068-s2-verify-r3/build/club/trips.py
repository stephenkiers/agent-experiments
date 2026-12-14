"""Setting up, changing, cancelling and showing trips."""

from . import accounts, bookings, clock, mail, validate
from .errors import Refused


def get_trip(ctx, trip_id):
    row = None
    if 0 < trip_id < 2**63:
        row = ctx.db.execute("SELECT * FROM trips WHERE id = ?", (trip_id,)).fetchone()
    if row is None:
        raise Refused(404, "There is no such trip")
    return row


def create(ctx, organiser, body):
    title = validate.text(body, "title")
    description = validate.text(body, "description", required=False, limit=2000)
    starts_at = validate.future_time(body, "starts_at", ctx.now)
    places = validate.places(body)
    trip_id = ctx.db.execute(
        "INSERT INTO trips (title, description, starts_at, places) VALUES (?, ?, ?, ?)",
        (title, description, starts_at, places),
    ).lastrowid
    ctx.db.execute("INSERT INTO trip_contacts VALUES (?, ?)", (trip_id, organiser["id"]))
    return {"id": trip_id}


def change(ctx, trip_id, body):
    trip = get_trip(ctx, trip_id)
    if trip["cancelled"]:
        raise Refused(409, "This trip has been cancelled")
    new = dict(trip)
    if "title" in body:
        new["title"] = validate.text(body, "title")
    if "description" in body:
        new["description"] = validate.text(body, "description", required=False, limit=2000)
    if "starts_at" in body or "places" in body:
        if trip["starts_at"] <= ctx.now:
            raise Refused(409, "This trip has already started, so its time and places cannot change")
        if "starts_at" in body:
            new["starts_at"] = validate.future_time(body, "starts_at", ctx.now)
        if "places" in body:
            new["places"] = validate.places(body)
    if "contacts" in body:
        _set_contacts(ctx, trip_id, body["contacts"])

    free = bookings.free_places(ctx, trip)
    ctx.db.execute(
        "UPDATE trips SET title = ?, description = ?, starts_at = ?, places = ? WHERE id = ?",
        (new["title"], new["description"], new["starts_at"], new["places"], trip_id),
    )
    if new["starts_at"] != trip["starts_at"]:
        was = clock.in_words(trip["starts_at"], ctx.config.timezone)
        for member in _everyone(ctx, trip_id):
            mail.about_trip(
                ctx, member, new, "changed", "New start time",
                f"The start time has changed. It was {was}; the new time is below.",
            )
    bookings.settle(ctx, new, free)
    return {}


def _set_contacts(ctx, trip_id, member_ids):
    if not isinstance(member_ids, list):
        raise Refused(400, "contacts must be a list of organisers' member ids")
    chosen = set()
    for member_id in member_ids:
        member = accounts.get_member(ctx, member_id)
        if not member["organiser"]:
            raise Refused(400, f"{member['name']} is not an organiser, so cannot be a trip contact")
        chosen.add(member["id"])
    ctx.db.execute("DELETE FROM trip_contacts WHERE trip_id = ?", (trip_id,))
    ctx.db.executemany("INSERT INTO trip_contacts VALUES (?, ?)", [(trip_id, m) for m in sorted(chosen)])


def contacts(ctx, trip_id):
    return ctx.db.execute(
        "SELECT m.* FROM trip_contacts c JOIN members m ON m.id = c.member_id "
        "WHERE c.trip_id = ? AND m.active AND m.organiser ORDER BY m.id",
        (trip_id,),
    ).fetchall()


def _everyone(ctx, trip_id):
    return bookings.on_trip(ctx, trip_id, "going") + bookings.on_trip(ctx, trip_id, "waiting")


def cancel(ctx, trip_id):
    trip = get_trip(ctx, trip_id)
    if trip["cancelled"]:
        return {}
    if trip["starts_at"] <= ctx.now:
        raise Refused(409, "This trip has already started")
    ctx.db.execute("UPDATE trips SET cancelled = 1 WHERE id = ?", (trip_id,))
    for member in _everyone(ctx, trip_id):
        mail.about_trip(ctx, member, trip, "cancelled", "Trip cancelled", "Sorry, this trip has been cancelled.")
    return {}


def _summary(ctx, trip, viewer):
    result = {
        "id": trip["id"],
        "title": trip["title"],
        "description": trip["description"],
        "starts_at": clock.iso(trip["starts_at"]),
        "places": trip["places"],
        "places_taken": bookings.places_taken(ctx, trip["id"]),
        "cancelled": bool(trip["cancelled"]),
    }
    own = bookings.find(ctx, trip["id"], viewer["id"])
    result["my_booking"] = bookings.state(ctx, own) if own else None
    return result


def show_all(ctx, viewer, include_past):
    rows = ctx.db.execute(
        "SELECT * FROM trips WHERE ? OR starts_at > ? ORDER BY starts_at, id", (include_past, ctx.now)
    ).fetchall()
    return {"trips": [_summary(ctx, trip, viewer) for trip in rows]}


def short_name(name):
    """"Mary O'Brien" is shown to other members as "Mary O."."""
    words = name.split()
    return words[0] if len(words) == 1 else f"{words[0]} {words[-1][0].upper()}."


def show(ctx, trip_id, viewer):
    """One trip. What is listed depends on who is asking: phone numbers are for organisers only."""
    trip = get_trip(ctx, trip_id)
    result = _summary(ctx, trip, viewer)
    if viewer["organiser"]:
        for status in ("going", "waiting"):
            result[status] = [
                {"member_id": b["member_id"], "name": b["name"], "phone": b["phone"], "guest_name": b["guest_name"]}
                for b in bookings.on_trip(ctx, trip_id, status)
            ]
        result["contacts"] = [{"member_id": m["id"], "name": m["name"]} for m in contacts(ctx, trip_id)]
    elif result["my_booking"] and result["my_booking"]["status"] == "going":
        result["going"] = [
            {"name": short_name(b["name"]), "guest_name": b["guest_name"] and short_name(b["guest_name"])}
            for b in bookings.on_trip(ctx, trip_id, "going")
        ]
    return result
