"""Creating, changing, cancelling and showing trips."""
from . import mail, signups, timeutil, validate, waiting
from .errors import Refused


def create(ctx, actor, body):
    title = validate.one_line(body.get("title"), "title")
    starts_at = timeutil.stamp(validate.future_time(body.get("starts_at"), ctx.now))
    places = validate.places(body.get("places"))
    description = validate.text(body.get("description"), "description", 4000, required=False)
    contacts = (_contacts(ctx, body["contacts"]) if "contacts" in body else [actor["id"]])
    trip_id = ctx.run("INSERT INTO trips (title, starts_at, places, description)"
                      " VALUES (?, ?, ?, ?)",
                      title, starts_at, places, description).lastrowid
    _set_contacts(ctx, trip_id, contacts)
    ctx.log(actor, "trip_created", trip_id,
            details=f"{title}, {ctx.when(starts_at)}, {places} places")
    return trip_id


def _contacts(ctx, value):
    if not isinstance(value, list):
        raise Refused("'contacts' must be a list of organiser ids.", 400)
    for member_id in value:
        if type(member_id) is not int or not ctx.one(
                "SELECT 1 FROM members WHERE id = ? AND active AND organiser", member_id):
            raise Refused(f"'contacts' may only list organisers; {member_id!r} is not one.", 400)
    return sorted(set(value))


def _set_contacts(ctx, trip_id, member_ids):
    ctx.run("DELETE FROM trip_contacts WHERE trip_id = ?", trip_id)
    for member_id in member_ids:
        ctx.run("INSERT INTO trip_contacts VALUES (?, ?)", trip_id, member_id)


def update(ctx, actor, trip_id, body):
    trip = signups.open_trip(ctx, trip_id)
    new = {}
    if "title" in body:
        new["title"] = validate.one_line(body["title"], "title")
    if "starts_at" in body:
        # Sending back the unchanged time is not a move.
        new["starts_at"] = timeutil.stamp(validate.future_time(body["starts_at"], ctx.now))
    if "places" in body:
        new["places"] = validate.places(body["places"])
    if "description" in body:
        new["description"] = validate.text(body["description"], "description", 4000,
                                           required=False)
    changed = {key: value for key, value in new.items() if value != trip[key]}

    notes = []
    if "contacts" in body:
        contacts = _contacts(ctx, body["contacts"])
        if contacts != [c["id"] for c in mail.trip_contacts(ctx, trip_id)]:
            _set_contacts(ctx, trip_id, contacts)
            notes.append(f"contacts: {contacts}")
    for key, value in changed.items():
        ctx.run(f"UPDATE trips SET {key} = ? WHERE id = ?", value, trip_id)
        notes.append(f"{key}: {trip[key]!r} -> {value!r}")
    if notes:
        ctx.log(actor, "trip_changed", trip_id, details="; ".join(notes))
    if not changed:
        return

    updated = ctx.one("SELECT * FROM trips WHERE id = ?", trip_id)
    # Someone moved up by this change hears once, in the email giving them the place.
    moved = waiting.settle(ctx, updated)
    lines = []
    if "title" in changed:
        lines.append(f"Name: was \"{trip['title']}\", now \"{updated['title']}\"")
    if "starts_at" in changed:
        lines.append(f"Time: was {ctx.when(trip['starts_at'])}, "
                     f"now {ctx.when(updated['starts_at'])}")
    if "description" in changed:
        lines.append(f"Details: now\n{updated['description'] or '(none)'}\n"
                     f"(they were: {trip['description'] or '(none)'})")
    if lines:
        for booking in _everyone(ctx, trip_id):
            if booking["member_id"] not in moved:
                mail.queue(ctx, "trip_changed", member=booking, trip=updated,
                           changes="\n".join(lines))


def _everyone(ctx, trip_id):
    """The members going or waiting, shaped like member rows."""
    return ctx.all("SELECT m.*, m.id AS member_id FROM bookings b"
                   " JOIN members m ON m.id = b.member_id WHERE b.trip_id = ? ORDER BY b.id",
                   trip_id)


def cancel(ctx, actor, trip_id, body):
    trip = signups.open_trip(ctx, trip_id)
    reason = validate.text(body.get("reason"), "reason", 1000, required=False)
    ctx.run("UPDATE trips SET cancelled = 1, cancel_reason = ? WHERE id = ?", reason, trip_id)
    ctx.run("UPDATE bookings SET hold_until = NULL WHERE trip_id = ?", trip_id)
    for member in _everyone(ctx, trip_id):
        mail.queue(ctx, "cancelled", member=member, trip=trip,
                   reason_line=f"\nReason: {reason}\n" if reason else "")
    ctx.log(actor, "trip_cancelled", trip_id, details=reason)


def short_name(name):
    """``Mary Olsen`` becomes ``Mary O.``; a single word stays as it is."""
    words = name.split()
    return f"{words[0]} {words[-1][0]}." if len(words) > 1 else name


def view(ctx, viewer, trip):
    """A trip as this viewer is allowed to see it."""
    result = {
        "id": trip["id"],
        "title": trip["title"],
        "starts_at": trip["starts_at"],
        "starts_at_local": ctx.when(trip["starts_at"]),
        "places": trip["places"],
        "places_taken": waiting.places_taken(ctx, trip["id"]),
        "description": trip["description"],
        "cancelled": bool(trip["cancelled"]),
    }
    if trip["cancelled"]:
        result["cancel_reason"] = trip["cancel_reason"]
    mine = ctx.one("SELECT * FROM bookings WHERE trip_id = ? AND member_id = ?",
                   trip["id"], viewer["id"])
    if mine:
        result["you"] = {**signups.status_of(ctx, trip["id"], viewer["id"]),
                         "guest_name": mine["guest_name"]}
        if mine["hold_until"] and not ctx.started(trip):
            result["you"]["place_held_until"] = mine["hold_until"]

    rows = ctx.all("SELECT b.status, b.guest_name, m.id, m.name, m.phone FROM bookings b"
                   " JOIN members m ON m.id = b.member_id WHERE b.trip_id = ? ORDER BY b.id",
                   trip["id"])
    if viewer["organiser"]:
        for status in ("going", "waiting"):
            result[status] = [
                {"member_id": r["id"], "name": r["name"], "phone": r["phone"],
                 "guest_name": r["guest_name"]}
                for r in rows if r["status"] == status]
        result["contacts"] = [c["id"] for c in mail.trip_contacts(ctx, trip["id"])]
    elif mine and mine["status"] == "going":
        result["going"] = [
            {"name": short_name(r["name"]) + (" + guest" if r["guest_name"] else "")}
            for r in rows if r["status"] == "going"]
    return result


def listing(ctx, viewer, include_past):
    sql = "SELECT * FROM trips"
    args = []
    if not include_past:
        sql += " WHERE starts_at > ?"
        args.append(timeutil.stamp(ctx.now))
    return [view(ctx, viewer, trip) for trip in ctx.all(sql + " ORDER BY starts_at, id", *args)]


def get(ctx, viewer, trip_id):
    trip = ctx.one("SELECT * FROM trips WHERE id = ?", trip_id)
    if trip is None:
        raise Refused("There is no such trip.", 404)
    return view(ctx, viewer, trip)
