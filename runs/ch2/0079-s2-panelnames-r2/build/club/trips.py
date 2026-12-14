"""Setting trips up, changing, cancelling and showing them."""
from . import bookings
from .clock import iso, local_text, parse
from .errors import Refused
from .mail import contacts_of
from .text import line, short_name


def _starts_at(ctx, value):
    try:
        stamp = parse(value)
    except (ValueError, OverflowError, OSError):
        raise Refused("bad_request", "starts_at must be a time like 2027-05-01T08:00:00Z.") from None
    if stamp <= ctx.now:
        raise Refused("bad_request", "The start time must be in the future.")
    return stamp


def _places(value):
    if type(value) is not int or not 1 <= value <= 100_000:
        raise Refused("bad_request", "places must be a whole number, at least 1.")
    return value


def _description(value):
    if not isinstance(value, str) or len(value) > 5000:
        raise Refused("bad_request", "description must be text of at most 5000 characters.")
    return value.strip()


def _fields(ctx, body):
    """The checked values of whichever trip fields were given."""
    checks = {
        "title": lambda v: line(v, "title"),
        "starts_at": lambda v: _starts_at(ctx, v),
        "places": _places,
        "meeting_point": lambda v: line(v, "meeting_point", required=False),
        "description": _description,
    }
    return {name: check(body[name]) for name, check in checks.items() if name in body}


def create(ctx, actor, body):
    for name in ("title", "starts_at", "places"):
        if name not in body:
            raise Refused("bad_request", f"{name} is needed.")
    fields = _fields(ctx, body)
    columns = ", ".join(fields)
    marks = ", ".join("?" * len(fields))
    trip_id = ctx.run(f"INSERT INTO trips ({columns}) VALUES ({marks})", *fields.values()).lastrowid
    ctx.run("INSERT INTO trip_contacts VALUES (?, ?)", trip_id, actor["id"])
    ctx.record(actor["id"], "trip_created", trip_id=trip_id)
    return {"id": trip_id}


def _check_editable(ctx, trip):
    if trip["starts_at"] <= ctx.now:
        raise Refused("trip_started", "This trip has started, so it can no longer be changed.")


def change(ctx, mailer, actor, trip_id, body):
    old = bookings.get_trip(ctx, trip_id)
    _check_editable(ctx, old)
    if old["cancelled"]:
        raise Refused("trip_cancelled", "A cancelled trip cannot be changed. Create a new one.")
    fields = _fields(ctx, body)
    contacts = _contacts(ctx, body["contacts"]) if "contacts" in body else None
    changed = {name: value for name, value in fields.items() if value != old[name]}

    if contacts is not None and contacts != [c["id"] for c in contacts_of(ctx, trip_id)]:
        ctx.run("DELETE FROM trip_contacts WHERE trip_id = ?", trip_id)
        for member_id in contacts:
            ctx.run("INSERT INTO trip_contacts VALUES (?, ?)", trip_id, member_id)
    elif not changed:
        return {}
    for name, value in changed.items():  # names come from _fields, not the caller
        ctx.run(f"UPDATE trips SET {name} = ? WHERE id = ?", value, trip_id)
    ctx.record(actor["id"], "trip_changed", trip_id=trip_id)

    if "starts_at" in changed:
        ctx.run("UPDATE trips SET place_was_offered = 0, empty_place_alerted = 0 WHERE id = ?",
                trip_id)
        ctx.run("UPDATE bookings SET reminded = 0, offered = 0 WHERE trip_id = ?", trip_id)
        trip = bookings.get_trip(ctx, trip_id)
        was = local_text(old["starts_at"], ctx.config.zone)
        for booking in ctx.all("SELECT member_id FROM bookings WHERE trip_id = ?", trip_id):
            bookings.tell(ctx, mailer, "time_changed", trip, booking["member_id"],
                          old_starts_at=was)
    bookings.settle(ctx, mailer, trip_id)
    return {}


def _contacts(ctx, value):
    if not isinstance(value, list) or not all(type(v) is int for v in value):
        raise Refused("bad_request", "contacts must be a list of organiser ids.")
    organisers = {row["id"] for row in
                  ctx.all("SELECT id FROM members WHERE organiser = 1 AND active = 1")}
    if not set(value) <= organisers:
        raise Refused("bad_request", "Every contact must be a current organiser.")
    return sorted(set(value))


def cancel(ctx, mailer, actor, trip_id, body):
    trip = bookings.get_trip(ctx, trip_id)
    _check_editable(ctx, trip)
    if trip["cancelled"]:
        return {}
    reason = body.get("reason")
    reason = line(reason, "reason", required=False, limit=1000) or None
    ctx.run("UPDATE trips SET cancelled = 1, cancel_reason = ? WHERE id = ?", reason, trip_id)
    ctx.record(actor["id"], "trip_cancelled", trip_id=trip_id)
    for booking in ctx.all("SELECT member_id FROM bookings WHERE trip_id = ?", trip_id):
        bookings.tell(ctx, mailer, "cancelled", trip, booking["member_id"],
                      reason=f"Reason: {reason}" if reason else "")
    return {}


def _summary(ctx, trip, viewer):
    return {
        "id": trip["id"],
        "title": trip["title"],
        "starts_at": iso(trip["starts_at"]),
        "places": trip["places"],
        "places_taken": bookings.places_taken(ctx, trip["id"]),
        "meeting_point": trip["meeting_point"],
        "description": trip["description"],
        "contacts": [c["id"] for c in contacts_of(ctx, trip["id"])],
        "cancelled": bool(trip["cancelled"]),
        "cancel_reason": trip["cancel_reason"],
        "me": bookings.state_of(ctx, trip, viewer["id"]),
    }


def listing(ctx, viewer, include_past):
    rows = ctx.all("SELECT * FROM trips WHERE starts_at > ? OR ? ORDER BY starts_at, id",
                   ctx.now, int(include_past))
    return {"trips": [_summary(ctx, trip, viewer) for trip in rows]}


def show(ctx, viewer, trip_id):
    """One trip. Only organisers see full names, phone numbers and the queue."""
    trip = bookings.get_trip(ctx, trip_id)
    result = _summary(ctx, trip, viewer)
    going = bookings.bookings_with(ctx, trip_id, "going")
    if viewer["organiser"]:
        def person(b):
            return {"member_id": b["member_id"], "name": b["name"], "phone": b["phone"],
                    "guest_name": b["guest_name"]}
        result["going"] = [person(b) for b in going]
        result["waiting"] = [person(b) for b in bookings.bookings_with(ctx, trip_id, "waiting")]
    elif result["me"]["status"] == "going":
        result["going"] = [
            {"name": (b["name"] if b["erased"] else short_name(b["name"]))
                     + ("" if b["guest_name"] is None else " + guest")}
            for b in going if b["member_id"] != viewer["id"] and not b["hidden"]]
    return result
