"""Setting trips up, and what each person is shown about them."""
from . import accounts, bookings, clock, fields, mail
from .errors import Refused


def create(ctx, organiser, body):
    trip_id = ctx.db.execute(
        "INSERT INTO trips (title, starts_at, places) VALUES (?, ?, ?)",
        (fields.text(body, "title"), fields.future_time(body, "starts_at", ctx.now),
         fields.whole_number(body.get("places"), "places"))).lastrowid
    ctx.db.execute("INSERT INTO contacts VALUES (?, ?)", (trip_id, organiser["id"]))
    return trip_id


def _set_contacts(ctx, trip_id, ids):
    if not isinstance(ids, list):
        raise Refused(400, "'contacts' must be a list of organisers' member ids.")
    ctx.db.execute("DELETE FROM contacts WHERE trip_id = ?", (trip_id,))
    for value in ids:
        member = accounts.get_member(ctx, fields.whole_number(value, "contacts"))
        if not member["organiser"]:
            raise Refused(400, "Only organisers can be contacts.")
        ctx.db.execute("INSERT OR IGNORE INTO contacts VALUES (?, ?)", (trip_id, member["id"]))


def _everyone_on(ctx, trip_id):
    return (bookings.of_trip(ctx, trip_id, "going")
            + bookings.of_trip(ctx, trip_id, "waiting"))


def update(ctx, trip_id, body):
    trip = bookings.get_trip(ctx, trip_id)
    bookings.require_open(ctx, trip)
    title = fields.text(body, "title") if "title" in body else trip["title"]
    starts_at = trip["starts_at"]
    if "starts_at" in body:
        starts_at = fields.future_time(body, "starts_at", ctx.now)
    places = trip["places"]
    if "places" in body:
        places = fields.whole_number(body["places"], "places")
    if "contacts" in body:
        _set_contacts(ctx, trip_id, body["contacts"])

    free = bookings.free_places(ctx, trip_id)
    ctx.db.execute("UPDATE trips SET title = ?, starts_at = ?, places = ? WHERE id = ?",
                   (title, starts_at, places, trip_id))
    moved = starts_at != trip["starts_at"]
    if moved:
        # A new time gets its own reminder and empty-place check.
        ctx.db.execute("DELETE FROM reminders WHERE trip_id = ?", (trip_id,))
        ctx.db.execute("UPDATE trips SET empty_alert_sent = 0 WHERE id = ?", (trip_id,))

    changes = []
    if title != trip["title"]:
        changes.append(f"It was called \"{trip['title']}\" and is now \"{title}\".")
    if moved:
        changes.append(f"It was due to start {mail.when(ctx.config, trip['starts_at'])}. "
                       "The new time is below.")
    if changes:
        changed = bookings.get_trip(ctx, trip_id)
        for booking in _everyone_on(ctx, trip_id):
            mail.about_trip(ctx.db, ctx.config, booking, changed, "change", "Trip changed",
                            " ".join(changes))
    bookings.settle(ctx, trip_id, free)


def cancel(ctx, trip_id):
    trip = bookings.get_trip(ctx, trip_id)
    bookings.require_open(ctx, trip)
    ctx.db.execute("UPDATE trips SET cancelled = 1 WHERE id = ?", (trip_id,))
    for booking in _everyone_on(ctx, trip_id):
        mail.about_trip(ctx.db, ctx.config, booking, trip, "cancelled", "Trip cancelled",
                        "Sorry, this trip has been cancelled.")


def _short_name(name):
    """'Mary O'Brien' becomes 'Mary O.'"""
    words = name.split()
    return words[0] if len(words) == 1 else f"{words[0]} {words[-1][0].upper()}."


def _summary(ctx, trip):
    return {"id": trip["id"], "title": trip["title"], "starts_at": trip["starts_at"],
            "places": trip["places"], "places_taken": bookings.places_taken(ctx, trip["id"]),
            "cancelled": bool(trip["cancelled"])}


def listing(ctx, include_past):
    rows = ctx.db.execute("SELECT * FROM trips WHERE ? OR starts_at > ? ORDER BY starts_at, id",
                          (include_past, clock.iso(ctx.now))).fetchall()
    return [_summary(ctx, row) for row in rows]


def detail(ctx, trip_id, viewer):
    """One trip. Full names and phone numbers are for organisers only."""
    trip = bookings.get_trip(ctx, trip_id)
    result = _summary(ctx, trip)
    mine = bookings.find(ctx, trip_id, viewer["id"])
    if mine:
        result["you"] = {**bookings.status_of(ctx, trip_id, viewer["id"]),
                         "guest_name": mine["guest_name"]}

    if viewer["organiser"]:
        for status in ("going", "waiting"):
            result[status] = [
                {"member_id": b["member_id"], "name": b["name"], "phone": b["phone"],
                 "guest_name": b["guest_name"]}
                for b in bookings.of_trip(ctx, trip_id, status)]
        result["contacts"] = [r["member_id"] for r in ctx.db.execute(
            "SELECT member_id FROM contacts WHERE trip_id = ? ORDER BY member_id", (trip_id,))]
    elif mine and mine["status"] == "going":
        others = []
        for booking in bookings.of_trip(ctx, trip_id, "going"):
            if booking["member_id"] == viewer["id"]:
                continue
            others.append({"name": _short_name(booking["name"])})
            if booking["guest_name"]:
                others.append({"name": _short_name(booking["guest_name"]), "guest": True})
        result["going"] = others
    return result
