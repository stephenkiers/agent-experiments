"""Setting up, changing, cancelling and showing trips."""
import json

from . import bookings, clock, mail, members, notices, validate
from .errors import Refused


def get(ctx, trip_id):
    trip = ctx.one("SELECT * FROM trips WHERE id = ?", trip_id)
    if not trip:
        raise Refused(404, "no such trip")
    return trip


def _contacts(ctx, value):
    if not isinstance(value, list) or len(value) > 50:
        raise Refused(400, "contacts must be a list of organisers' member ids")
    ids = []
    for member_id in value:
        validate.whole_number(member_id, "contacts", high=2**62)
        if not members.get(ctx, member_id)["organiser"]:
            raise Refused(400, "contacts must all be organisers")
        if member_id not in ids:
            ids.append(member_id)
    return ids


def _set_contacts(ctx, trip_id, ids):
    ctx.run("DELETE FROM trip_contacts WHERE trip_id = ?", trip_id)
    for member_id in ids:
        ctx.run("INSERT INTO trip_contacts (trip_id, member_id) VALUES (?, ?)", trip_id, member_id)


def create(ctx, actor, body):
    title = validate.text(body, "title")
    description = validate.text(body, "description", required=False, limit=4000, lines=True)
    starts = validate.start_time(body.get("starts_at"), ctx.time)
    places = validate.whole_number(body.get("places"), "places")
    contacts = _contacts(ctx, body["contacts"]) if "contacts" in body else [actor["id"]]
    trip_id = ctx.run(
        "INSERT INTO trips (title, description, starts_at, places) VALUES (?, ?, ?, ?)",
        title, description, clock.iso(starts), places).lastrowid
    _set_contacts(ctx, trip_id, contacts)
    ctx.log(actor, "trip_created", trip_id,
            detail=f"{title}, {ctx.settings.short(starts)}, {places} places")
    return trip_id


def change(ctx, actor, trip_id, body):
    trip = get(ctx, trip_id)
    fixed = trip["cancelled"] or clock.parse(trip["starts_at"]) <= ctx.time
    if fixed and set(body) - {"contacts"}:
        raise Refused(409, "a trip that has started or been cancelled cannot be changed,"
                           " apart from its contacts")
    changes = {}
    if "title" in body:
        changes["title"] = validate.text(body, "title")
    if "description" in body:
        changes["description"] = validate.text(
            body, "description", required=False, limit=4000, lines=True)
    if "starts_at" in body:
        changes["starts_at"] = clock.iso(validate.start_time(body["starts_at"], ctx.time))
    if "places" in body:
        changes["places"] = validate.whole_number(body["places"], "places")
    contacts = _contacts(ctx, body["contacts"]) if "contacts" in body else None
    changes = {k: v for k, v in changes.items() if v != trip[k]}

    free_before = bookings.free_places(ctx, trip)
    if contacts is not None:
        _set_contacts(ctx, trip_id, contacts)
        ctx.log(actor, "trip_contacts_changed", trip_id,
                detail=", ".join(members.get(ctx, i)["name"] for i in contacts) or "none")
    if not changes:
        return
    columns = ", ".join(f"{column} = ?" for column in changes)
    ctx.run(f"UPDATE trips SET {columns} WHERE id = ?", *changes.values(), trip_id)
    ctx.log(actor, "trip_changed", trip_id, detail="; ".join(
        f"{key}: {trip[key]!r} to {value!r}" for key, value in changes.items()))

    updated = get(ctx, trip_id)
    news = []
    if "title" in changes:
        news.append(f"The name has changed from {trip['title']} to {updated['title']}.")
    if "starts_at" in changes:
        old = ctx.settings.describe(clock.parse(trip["starts_at"]))
        new = ctx.settings.describe(clock.parse(updated["starts_at"]))
        news.append(f"It now starts on {new} (it was {old}).")
        # Anything queued about the old time is now wrong.
        for booking in bookings.for_trip(ctx, trip_id, "going"):
            bookings.forget_unsent_reminder(ctx, trip_id, booking["member_id"])
        mail.withdraw(ctx, trip_id=trip_id, kinds=("reminder",))
    if "description" in changes:
        news.append("The trip details have changed:\n" + (updated["description"] or "(none)"))
    if news:
        for status in ("going", "waiting"):
            for booking in bookings.for_trip(ctx, trip_id, status):
                notices.send(ctx, "trip_changed", bookings.person(booking), updated, expires=True,
                             changes="\n".join(news))
    bookings.settle(ctx, trip_id, free_before)


def cancel(ctx, actor, trip_id, body):
    trip = get(ctx, trip_id)
    if trip["cancelled"]:
        raise Refused(409, "this trip is already cancelled")
    if clock.parse(trip["starts_at"]) <= ctx.time:
        raise Refused(409, "this trip has already started")
    reason = validate.text(body, "reason", required=False, limit=1000, lines=True)
    ctx.run("UPDATE trips SET cancelled = 1 WHERE id = ?", trip_id)
    ctx.log(actor, "trip_cancelled", trip_id, detail=reason)
    mail.withdraw(ctx, trip_id=trip_id)
    for status in ("going", "waiting"):
        for booking in bookings.for_trip(ctx, trip_id, status):
            notices.send(ctx, "trip_cancelled", bookings.person(booking), trip,
                         reason=f"Reason: {reason}" if reason else "")


def _summary(ctx, viewer, trip):
    mine = bookings.find(ctx, trip["id"], viewer["id"])
    result = {
        "id": trip["id"],
        "title": trip["title"],
        "description": trip["description"],
        "starts_at": trip["starts_at"],
        "starts_at_local": ctx.settings.short(clock.parse(trip["starts_at"])),
        "places": trip["places"],
        "places_taken": bookings.places_taken(ctx, trip["id"]),
        "cancelled": bool(trip["cancelled"]),
        "contacts": [row["member_id"] for row in ctx.all(
            "SELECT member_id FROM trip_contacts WHERE trip_id = ? ORDER BY member_id",
            trip["id"])],
        "my_status": mine["status"] if mine else None,
    }
    if mine:
        result["my_guests"] = json.loads(mine["guests"])
        if mine["status"] == "waiting":
            result["my_position"] = bookings.position(ctx, mine)
    return result


def short_name(name):
    """Mary O'Brien is shown to other members as 'Mary O.'"""
    parts = name.split()
    return f"{parts[0]} {parts[-1][0].upper()}." if len(parts) > 1 else name


def show(ctx, viewer, trip_id):
    trip = get(ctx, trip_id)
    result = _summary(ctx, viewer, trip)
    if viewer["organiser"]:
        for status in ("going", "waiting"):
            result[status] = [{
                "member_id": b["member_id"], "name": b["name"], "phone": b["phone"],
                "guests": json.loads(b["guests"]),
                "guest_name": ", ".join(json.loads(b["guests"])) or None,
            } for b in bookings.for_trip(ctx, trip_id, status)]
    elif result["my_status"] == "going":
        result["going"] = []
        for booking in bookings.for_trip(ctx, trip_id, "going"):
            if booking["member_id"] != viewer["id"] and not booking["hidden"]:
                guests = len(json.loads(booking["guests"]))
                suffix = "" if not guests else " + guest" if guests == 1 else f" + {guests} guests"
                result["going"].append(short_name(booking["name"]) + suffix)
    return result


def listing(ctx, viewer, include_past):
    """Soonest first. Past trips only on request, and then after the upcoming ones."""
    upcoming = ctx.all("SELECT * FROM trips WHERE starts_at > ? ORDER BY starts_at, id", ctx.now)
    if include_past:
        upcoming += ctx.all(
            "SELECT * FROM trips WHERE starts_at <= ? ORDER BY starts_at DESC, id", ctx.now)
    return [_summary(ctx, viewer, trip) for trip in upcoming]
