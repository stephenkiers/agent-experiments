"""Setting up, changing, cancelling and showing trips."""
from . import bookings, clock, fields, history, mail, notify
from .errors import Refused


def get(ctx, trip_id):
    row = ctx.one("SELECT * FROM trips WHERE id = ?", trip_id)
    if row is None:
        raise Refused("There is no such trip.", 404)
    return row


def create(ctx, actor, body):
    title = fields.text(body.get("title"), "A title", limit=120)
    starts_at = fields.future_time(body.get("starts_at"), ctx.now)
    places = fields.places(body.get("places"))
    trip_id = ctx.run("INSERT INTO trips (title, starts_at, places) VALUES (?, ?, ?)",
                      title, starts_at, places).lastrowid
    ctx.run("INSERT INTO trip_contacts VALUES (?, ?)", trip_id, actor["id"])
    history.record(ctx, actor["id"], "trip_created", trip_id=trip_id, title=title,
                   starts_at=clock.to_iso(starts_at), places=places)
    return trip_id


def _editable(ctx, trip):
    if ctx.now >= trip["starts_at"]:
        raise Refused("This trip has already started, so it can't be changed.")
    if trip["cancelled"]:
        raise Refused("This trip has been cancelled. Create a new one instead.")


def _contact_ids(ctx, value):
    if not isinstance(value, list) or any(type(item) is not int for item in value):
        raise Refused("contacts must be a list of organisers' member ids.", 400)
    ids = sorted(set(value))
    for member_id in ids:
        if not ctx.one("SELECT 1 FROM members WHERE id = ? AND active AND organiser", member_id):
            raise Refused("Only organisers can be contacts for a trip.", 400)
    return ids


def change(ctx, actor, trip_id, body):
    """Check everything first, then apply, then tell the people affected."""
    trip = get(ctx, trip_id)
    _editable(ctx, trip)
    updates = {}
    if "title" in body:
        updates["title"] = fields.text(body["title"], "A title", limit=120)
    if "places" in body:
        updates["places"] = fields.places(body["places"])
    if "starts_at" in body:
        updates["starts_at"] = fields.future_time(body["starts_at"], ctx.now)
    updates = {key: value for key, value in updates.items() if value != trip[key]}
    contact_ids = _contact_ids(ctx, body["contacts"]) if "contacts" in body else None

    free_before = bookings.free_places(ctx, trip)
    details = {}
    if contact_ids is not None:
        old = [row["id"] for row in notify.contacts(ctx, trip_id)]
        if old != contact_ids:
            ctx.run("DELETE FROM trip_contacts WHERE trip_id = ?", trip_id)
            for member_id in contact_ids:
                ctx.run("INSERT INTO trip_contacts VALUES (?, ?)", trip_id, member_id)
            details["contacts"] = [old, contact_ids]
    for key, value in updates.items():
        ctx.run(f"UPDATE trips SET {key} = ? WHERE id = ?", value, trip_id)  # key is ours
        shown = clock.to_iso if key == "starts_at" else lambda same: same
        details[key] = [shown(trip[key]), shown(value)]
    if not details:
        return
    history.record(ctx, actor["id"], "trip_changed", trip_id=trip_id, **details)

    if "starts_at" in updates:
        bookings.close_offer(ctx, trip_id)  # any offer is made again with the new time
        ctx.run("UPDATE trips SET version = version + 1 WHERE id = ?", trip_id)
        mail.withdraw(ctx, "reminder", "time_changed", trip_id=trip_id)
        changed = get(ctx, trip_id)
        old_when = clock.describe(trip["starts_at"], ctx.config["zone"])
        for member in _signed_up(ctx, trip_id):
            notify.send(ctx, "time_changed", member, trip=changed, old_when=old_when,
                        expires_at=changed["starts_at"])
    bookings.settle(ctx, trip_id, free_before)


def _signed_up(ctx, trip_id):
    return ctx.all("SELECT m.* FROM bookings b JOIN members m ON m.id = b.member_id"
                   " WHERE b.trip_id = ? ORDER BY b.id", trip_id)


def cancel(ctx, actor, trip_id, reason=None):
    trip = get(ctx, trip_id)
    if trip["cancelled"]:
        return
    _editable(ctx, trip)
    reason = fields.text(reason, "The reason", required=False, limit=500)
    ctx.run("UPDATE trips SET cancelled = 1, offer_open = 0 WHERE id = ?", trip_id)
    mail.withdraw(ctx, "reminder", "place_free", "place_still_empty", "time_changed",
                  trip_id=trip_id)
    history.record(ctx, actor["id"], "trip_cancelled", trip_id=trip_id, reason=reason)
    for member in _signed_up(ctx, trip_id):
        notify.send(ctx, "cancelled", member, trip=trip,
                    reason_line=f"Reason: {reason}" if reason else "")


# ---- what people see --------------------------------------------------------


def short_name(name):
    """'Mary O.' for 'Mary Olwen'."""
    words = name.split()
    if len(words) < 2:
        return name
    return f"{words[0]} {words[-1][0].upper()}."


def summary(ctx, viewer, trip):
    return {
        "id": trip["id"],
        "title": trip["title"],
        "starts_at": clock.to_iso(trip["starts_at"]),
        "starts_at_local": clock.local(trip["starts_at"], ctx.config["zone"])
        .strftime("%Y-%m-%d %H:%M"),
        "places": trip["places"],
        "places_taken": bookings.places_taken(ctx, trip["id"]),
        "cancelled": bool(trip["cancelled"]),
        "you": bookings.standing(ctx, trip, viewer["id"]),
    }


def listing(ctx, viewer, include_past=False):
    rows = ctx.all("SELECT * FROM trips WHERE ? OR starts_at > ? ORDER BY starts_at, id",
                   include_past, ctx.now)
    return [summary(ctx, viewer, row) for row in rows]


def _on_trip(ctx, trip_id):
    return ctx.all(
        "SELECT b.status, b.guest_name, m.id AS member_id, m.name, m.phone, m.hidden"
        " FROM bookings b JOIN members m ON m.id = b.member_id"
        " WHERE b.trip_id = ? ORDER BY b.id", trip_id,
    )


def _for_organiser(row):
    person = {"member_id": row["member_id"], "name": row["name"], "phone": row["phone"]}
    if row["guest_name"] is not None:
        person["guest_name"] = row["guest_name"]
    if row["hidden"]:
        person["hidden"] = True
    return person


def view(ctx, viewer, trip_id):
    """One trip. What is included depends on who is asking."""
    trip = get(ctx, trip_id)
    result = summary(ctx, viewer, trip)
    people = _on_trip(ctx, trip_id)
    if viewer["organiser"]:
        for status in ("going", "waiting"):
            result[status] = [_for_organiser(row) for row in people if row["status"] == status]
        result["contacts"] = [row["id"] for row in notify.contacts(ctx, trip_id)]
    elif result["you"]["status"] == "going":
        # First name and initial only; never phone numbers or guests' names.
        result["going"] = [
            short_name(row["name"]) + (" + guest" if row["guest_name"] is not None else "")
            for row in people
            if row["status"] == "going" and not row["hidden"] and row["member_id"] != viewer["id"]
        ]
    return result
