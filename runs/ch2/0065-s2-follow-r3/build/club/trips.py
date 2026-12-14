"""Setting up, changing and showing trips."""

from . import bookings, mail, validate
from .clock import format_time
from .errors import Refused


def create(ctx, creator, data):
    title = validate.text(data.get("title"), "title")
    starts_at = validate.future_time(data.get("starts_at"), "starts_at", ctx.now)
    places = validate.places(data.get("places"))
    trip_id = ctx.db.execute(
        "INSERT INTO trips (title, starts_at, places) VALUES (?, ?, ?)",
        (title, format_time(starts_at), places),
    ).lastrowid
    _set_contacts(ctx, trip_id, [creator["id"]])
    bookings.settle(ctx, trip_id)
    return trip_id


def change(ctx, trip_id, data):
    """Apply a PATCH. Everything is checked before anything is saved."""
    trip = bookings.get_trip(ctx, trip_id)
    if trip["cancelled"]:
        raise Refused(409, "This trip has been cancelled")
    if bookings.has_started(ctx, trip) and ("starts_at" in data or "places" in data):
        raise Refused(409, "This trip has already started")

    new = {}
    if "title" in data:
        new["title"] = validate.text(data["title"], "title")
    if "starts_at" in data:
        new["starts_at"] = format_time(
            validate.future_time(data["starts_at"], "starts_at", ctx.now))
    if "places" in data:
        new["places"] = validate.places(data["places"])
    if "contacts" in data:
        _set_contacts(ctx, trip_id, data["contacts"])  # a refusal rolls everything back
    for column, value in new.items():  # column names come from the lines above only
        ctx.db.execute(f"UPDATE trips SET {column} = ? WHERE id = ?", (value, trip_id))

    if new.get("starts_at", trip["starts_at"]) != trip["starts_at"]:
        _announce_new_time(ctx, trip_id, trip["starts_at"])
    bookings.settle(ctx, trip_id)


def _announce_new_time(ctx, trip_id, old_starts_at):
    # The new time gets its own reminder.
    ctx.db.execute("DELETE FROM reminders_sent WHERE trip_id = ?", (trip_id,))
    trip = bookings.get_trip(ctx, trip_id)
    for booking in bookings.on_trip(ctx, trip_id):
        mail.about_trip(ctx, booking, trip, "time_changed", "New start time",
                        f"The start time has changed. It was {mail.when(ctx, old_starts_at)}.")


def _set_contacts(ctx, trip_id, member_ids):
    if not isinstance(member_ids, list):
        raise Refused(400, "contacts must be a list of organisers' member ids")
    for member_id in member_ids:
        validate.integer(member_id, "each contact")
        if not ctx.db.execute(
            "SELECT 1 FROM members WHERE id = ? AND organiser AND active", (member_id,)
        ).fetchone():
            raise Refused(400, f"Contact {member_id} is not an organiser")
    ctx.db.execute("DELETE FROM trip_contacts WHERE trip_id = ?", (trip_id,))
    ctx.db.executemany(
        "INSERT INTO trip_contacts (trip_id, member_id) VALUES (?, ?)",
        [(trip_id, member_id) for member_id in set(member_ids)],
    )


def cancel(ctx, trip_id):
    trip = bookings.get_trip(ctx, trip_id)
    if trip["cancelled"]:
        raise Refused(409, "This trip is already cancelled")
    if bookings.has_started(ctx, trip):
        raise Refused(409, "This trip has already started")
    ctx.db.execute("UPDATE trips SET cancelled = 1 WHERE id = ?", (trip_id,))
    for booking in bookings.on_trip(ctx, trip_id):
        mail.about_trip(ctx, booking, trip, "cancelled", "Cancelled",
                        "I'm sorry, this trip has been cancelled.")


# ---- Views ------------------------------------------------------------------

def _summary(ctx, trip, viewer):
    """What anyone logged in may know, plus the viewer's own booking."""
    you = bookings.status_of(ctx, trip["id"], viewer["id"])
    if you:
        you["guest_name"] = bookings.find(ctx, trip["id"], viewer["id"])["guest_name"]
    return {
        "id": trip["id"],
        "title": trip["title"],
        "starts_at": trip["starts_at"],
        "places": trip["places"],
        "places_taken": bookings.places_taken(ctx, trip["id"]),
        "cancelled": bool(trip["cancelled"]),
        "you": you,
    }


def listing(ctx, viewer, include_past=False):
    rows = ctx.db.execute(
        "SELECT * FROM trips WHERE ? OR starts_at > ? ORDER BY starts_at, id",
        (include_past, format_time(ctx.now)),
    ).fetchall()
    return [_summary(ctx, trip, viewer) for trip in rows]


def short_name(name):
    """'Mary O'Brien' -> 'Mary O.'"""
    words = name.split()
    return f"{words[0]} {words[-1][0].upper()}." if len(words) > 1 else " ".join(words)


def detail(ctx, viewer, trip_id):
    trip = bookings.get_trip(ctx, trip_id)
    view = _summary(ctx, trip, viewer)
    going = bookings.on_trip(ctx, trip_id, "going")

    if viewer["organiser"]:
        def full(b):
            return {"member_id": b["member_id"], "name": b["name"], "phone": b["phone"],
                    "guest_name": b["guest_name"]}

        view["going"] = [full(b) for b in going]
        view["waiting"] = [full(b) for b in bookings.on_trip(ctx, trip_id, "waiting")]
        view["contacts"] = [row["member_id"] for row in ctx.db.execute(
            "SELECT member_id FROM trip_contacts WHERE trip_id = ? ORDER BY member_id",
            (trip_id,))]
    elif view["you"] and view["you"]["status"] == "going":
        # Short names only: surnames and phone numbers are for organisers.
        view["going"] = []
        for booking in going:
            if booking["member_id"] != viewer["id"]:
                view["going"].append({"name": short_name(booking["name"])})
                if booking["guest_name"]:
                    view["going"].append({"name": short_name(booking["guest_name"])})
    return view
