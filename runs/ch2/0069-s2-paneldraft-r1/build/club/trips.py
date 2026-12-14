"""Setting trips up, changing, cancelling and showing them."""
import json

from . import bookings, clock, fields, mail
from .errors import Refused


def get(ctx, trip_id):
    trip = ctx.one("SELECT * FROM trips WHERE id = ?", trip_id)
    if trip is None:
        raise Refused(404, "There is no such trip.")
    return trip


def _future_start(ctx, body):
    starts_at = fields.moment(body, "starts_at")
    if starts_at <= ctx.now:
        raise Refused(400, "A trip must start in the future.")
    return starts_at


def _contacts(ctx, body):
    ids = body.get("contacts")
    if not isinstance(ids, list) or any(type(i) is not int or not 0 < i < 10 ** 15 for i in ids):
        raise Refused(400, "'contacts' must be a list of organisers' member ids.")
    for member_id in ids:
        if not ctx.one("SELECT 1 FROM members WHERE id = ? AND active AND organiser", member_id):
            raise Refused(400, "Only current organisers can be contacts.")
    return sorted(set(ids))


def _set_contacts(ctx, trip_id, ids):
    ctx.run("DELETE FROM trip_contacts WHERE trip_id = ?", trip_id)
    for member_id in ids:
        ctx.run("INSERT INTO trip_contacts VALUES (?, ?)", trip_id, member_id)


def create(ctx, actor, body):
    title = fields.text(body, "title", required=True)
    starts_at = _future_start(ctx, body)
    places = fields.whole_number(body, "places")
    description = fields.text(body, "description", "", max_length=5000, multiline=True)
    meeting_point = fields.text(body, "meeting_point", "", max_length=500)
    contacts = _contacts(ctx, body) if "contacts" in body else [actor["id"]]
    trip_id = ctx.run(
        "INSERT INTO trips (title, starts_at, places, description, meeting_point) "
        "VALUES (?, ?, ?, ?, ?)", title, starts_at, places, description, meeting_point).lastrowid
    _set_contacts(ctx, trip_id, contacts)
    ctx.record(actor, "trip_created", trip_id, title=title, starts_at=clock.iso(starts_at),
               places=places)
    return trip_id


def _tell_everyone(ctx, kind, trip, **values):
    """Everyone going or waiting."""
    for row in ctx.all(
            "SELECT m.* FROM bookings b JOIN members m ON m.id = b.member_id "
            "WHERE b.trip_id = ? ORDER BY b.id", trip["id"]):
        mail.queue(ctx, kind, row["email"], row["id"], trip, name=row["name"], **values)


def update(ctx, actor, trip_id, body):
    old = get(ctx, trip_id)
    bookings.require_open(ctx, old)
    new = {}
    if "title" in body:
        new["title"] = fields.text(body, "title", required=True)
    if "starts_at" in body:
        # An unchanged time, as sent by an edit form, is not a change.
        if fields.moment(body, "starts_at") != old["starts_at"]:
            new["starts_at"] = _future_start(ctx, body)
    if "places" in body:
        new["places"] = fields.whole_number(body, "places")
    if "description" in body:
        new["description"] = fields.text(body, "description", max_length=5000, multiline=True)
    if "meeting_point" in body:
        new["meeting_point"] = fields.text(body, "meeting_point", max_length=500)
    contacts = _contacts(ctx, body) if "contacts" in body else None

    changed = {key: value for key, value in new.items() if value != old[key]}
    before = bookings.free_places(ctx, old)
    for column, value in changed.items():        # column names come from the list above
        ctx.run(f"UPDATE trips SET {column} = ? WHERE id = ?", value, trip_id)
    if "starts_at" in changed:
        ctx.run("UPDATE trips SET time_version = time_version + 1 WHERE id = ?", trip_id)
    if contacts is not None:
        _set_contacts(ctx, trip_id, contacts)

    details = {key: {"from": old[key], "to": value} for key, value in changed.items()}
    if "starts_at" in details:
        details["starts_at"] = {k: clock.iso(v) for k, v in details["starts_at"].items()}
    if contacts is not None:
        details["contacts"] = contacts
    if details:
        ctx.record(actor, "trip_changed", trip_id, **details)

    trip = get(ctx, trip_id)
    if "starts_at" in changed:
        _tell_everyone(ctx, "time_changed", trip,
                       old_time=ctx.long_time(old["starts_at"]),
                       new_time=ctx.long_time(trip["starts_at"]))
    if "title" in changed:
        _tell_everyone(ctx, "title_changed", trip, old_title=old["title"])
    if "meeting_point" in changed:
        _tell_everyone(ctx, "meeting_point_changed", trip,
                       old_meeting_point=old["meeting_point"] or "not given",
                       new_meeting_point=trip["meeting_point"] or "not given")
    after = bookings.free_places(ctx, trip)
    freed = "places" in changed and after > max(before, 0)
    if freed and bookings.is_late(ctx, trip) and bookings.waiting_list(ctx, trip_id):
        bookings.tell_contacts(ctx, "contact_place_free", trip)
    bookings.fill(ctx, trip, freed)


def cancel(ctx, actor, trip_id, body):
    trip = get(ctx, trip_id)
    bookings.require_open(ctx, trip)
    reason = fields.text(body, "reason", "", max_length=2000, multiline=True)
    ctx.run("UPDATE trips SET cancelled = 1, cancel_reason = ? WHERE id = ?", reason, trip_id)
    ctx.record(actor, "trip_cancelled", trip_id, reason=reason)
    _tell_everyone(ctx, "cancelled", get(ctx, trip_id),
                   reason=f"Reason: {reason}" if reason else "")


def _summary(ctx, trip, viewer):
    result = {
        "id": trip["id"], "title": trip["title"], "starts_at": clock.iso(trip["starts_at"]),
        "starts_at_local": ctx.short_time(trip["starts_at"]), "places": trip["places"],
        "places_taken": bookings.places_taken(ctx, trip["id"]),
        "description": trip["description"], "meeting_point": trip["meeting_point"],
        "cancelled": bool(trip["cancelled"]), "cancel_reason": trip["cancel_reason"],
        "started": ctx.now >= trip["starts_at"],
        "status": None,
    }
    mine = bookings.find(ctx, trip["id"], viewer["id"])
    if mine:
        result.update(bookings.status_of(ctx, mine))
        result["guest_names"] = json.loads(mine["guests"])
    if viewer["organiser"]:
        result["contacts"] = [m["id"] for m in mail.trip_contacts(ctx, trip["id"])]
    return result


def listing(ctx, viewer, include_past):
    rows = ctx.all("SELECT * FROM trips WHERE ?1 OR starts_at > ?2 ORDER BY starts_at, id",
                   include_past, ctx.now)
    return [_summary(ctx, trip, viewer) for trip in rows]


def _short_name(name):
    """"Mary O'Brien" becomes "Mary O."."""
    parts = name.split()
    return f"{parts[0]} {parts[-1][0].upper()}." if len(parts) > 1 else name


def detail(ctx, viewer, trip_id):
    """What one person may see of a trip. Phone numbers are for organisers only."""
    trip = get(ctx, trip_id)
    result = _summary(ctx, trip, viewer)
    people = ctx.all(
        "SELECT b.status, b.guests, m.id, m.name, m.phone FROM bookings b "
        "JOIN members m ON m.id = b.member_id WHERE b.trip_id = ? ORDER BY b.id", trip_id)
    result["going_count"] = result["places_taken"]
    if viewer["organiser"]:
        for status in ("going", "waiting"):
            result[status] = [
                {"member_id": p["id"], "name": p["name"], "phone": p["phone"],
                 "guest_names": json.loads(p["guests"])}
                for p in people if p["status"] == status]
    elif result["status"] == "going":
        result["going"] = []
        for person in people:
            if person["status"] == "going" and person["id"] != viewer["id"]:
                count = len(json.loads(person["guests"]))
                extra = "" if not count else " + guest" if count == 1 else f" + {count} guests"
                result["going"].append(_short_name(person["name"]) + extra)
    return result
