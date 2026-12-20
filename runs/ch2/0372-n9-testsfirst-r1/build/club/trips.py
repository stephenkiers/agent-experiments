"""Creating, changing, cancelling and showing trips."""
from . import bookings, clock, fields, waitlist
from .errors import Refused


def _contacts(ctx, value):
    if not isinstance(value, list):
        raise Refused(400, "Contacts must be a list of organisers.")
    for member_id in value:
        member = ctx.member(member_id) if type(member_id) is int and 0 < member_id < 2**62 else None
        if member is None or not (member["active"] and member["organiser"]):
            raise Refused(400, "Only current organisers can be contacts for a trip.")
    return set(value)


def _meeting_point(body):
    value = fields.line(body, "meeting_point", "the meeting point as text", required=False)
    if len(value) > 200:
        raise Refused(400, "The meeting point can be at most 200 characters.")
    return value


def _set_contacts(ctx, trip_id, member_ids):
    ctx.run("DELETE FROM contacts WHERE trip_id = ?", trip_id)
    for member_id in member_ids:
        ctx.run("INSERT INTO contacts VALUES (?, ?)", trip_id, member_id)


def create(ctx, actor, body):
    title = fields.line(body, "title", "the trip a title")
    starts_at = fields.future_time(body.get("starts_at"), ctx.now)
    places = fields.places(body)
    description = fields.text(body, "description", "the description as text", required=False)
    meeting_point = _meeting_point(body)
    contacts = _contacts(ctx, body.get("contacts", [actor["id"]]))
    reserve_limit = fields.reserve_limit(body)
    trip_id = ctx.run("INSERT INTO trips (title, starts_at, places, description, meeting_point,"
                      " reserve_limit) VALUES (?, ?, ?, ?, ?, ?)",
                      title, starts_at, places, description, meeting_point,
                      reserve_limit).lastrowid
    _set_contacts(ctx, trip_id, contacts)
    ctx.log("trip_create", actor["id"], trip_id=trip_id)
    return {"id": trip_id}


def copy(ctx, trip_id, actor, body):
    """A new trip like an earlier one (cancelled and past ones too), with
    nobody booked on it."""
    trip = ctx.trip(trip_id)
    if trip is None:
        raise Refused(404, "There is no such trip.")
    starts_at = fields.future_time(body.get("starts_at"), ctx.now)
    new_id = ctx.run("INSERT INTO trips (title, starts_at, places, description, meeting_point,"
                     " reserve_limit) SELECT title, ?, places, description, meeting_point,"
                     " reserve_limit FROM trips"
                     " WHERE id = ?", starts_at, trip_id).lastrowid
    ctx.run("INSERT INTO contacts SELECT ?, member_id FROM contacts WHERE trip_id = ?",
            new_id, trip_id)
    ctx.log("trip_create", actor["id"], trip_id=new_id)
    return {"id": new_id}


def update(ctx, trip_id, actor, body):
    trip = ctx.trip(trip_id)
    if trip is None:
        raise Refused(404, "There is no such trip.")
    if trip["cancelled"] or any(k in body for k in ("title", "starts_at", "places", "reserve_limit")):
        bookings.open_trip(ctx, trip_id)

    changes = {}
    if "title" in body:
        changes["title"] = fields.line(body, "title", "the trip a title")
    if "places" in body:
        changes["places"] = fields.places(body)
    if "reserve_limit" in body:
        changes["reserve_limit"] = fields.reserve_limit(body)
    if "description" in body:
        changes["description"] = fields.text(body, "description", "the description as text",
                                             required=False)
    if "meeting_point" in body:
        changes["meeting_point"] = _meeting_point(body)
    if "starts_at" in body:
        try:
            unchanged = clock.stamp(clock.parse(body["starts_at"])) == trip["starts_at"]
        except (ValueError, AttributeError, OverflowError):
            unchanged = False
        if not unchanged:
            changes["starts_at"] = fields.future_time(body["starts_at"], ctx.now)
    if "contacts" in body:
        _set_contacts(ctx, trip_id, _contacts(ctx, body["contacts"]))
    for column, value in changes.items():   # column names come from the code above
        ctx.run(f"UPDATE trips SET {column} = ? WHERE id = ?", value, trip_id)
    ctx.log("trip_update", actor["id"], trip_id=trip_id)

    if "starts_at" in changes:
        ctx.run("UPDATE trips SET schedule = schedule + 1 WHERE id = ?", trip_id)
        ctx.run("UPDATE bookings SET offer_expires_at = NULL, offer_lapsed = 0, told_free = 0"
                " WHERE trip_id = ?", trip_id)
        ctx.mailer.withdraw(ctx.conn, trip_id)
        _email_everyone_booked(ctx, ctx.trip(trip_id), "trip_changed")
    waitlist.settle(ctx, trip_id)
    return view(ctx, ctx.trip(trip_id), actor, detail=True)


def cancel(ctx, trip_id, actor, body):
    bookings.open_trip(ctx, trip_id)
    reason = fields.text(body, "reason", "the reason as text", required=False)
    ctx.run("UPDATE trips SET cancelled = 1, cancel_reason = ? WHERE id = ?", reason, trip_id)
    ctx.run("UPDATE bookings SET offer_expires_at = NULL WHERE trip_id = ?", trip_id)
    ctx.log("trip_cancel", actor["id"], trip_id=trip_id)
    ctx.mailer.withdraw(ctx.conn, trip_id)
    _email_everyone_booked(ctx, ctx.trip(trip_id), "trip_cancelled")
    return view(ctx, ctx.trip(trip_id), actor, detail=True)


def reopen(ctx, trip_id, actor):
    """Put a cancelled trip back on, with everyone booked as they were."""
    trip = ctx.trip(trip_id)
    if trip is None:
        raise Refused(404, "There is no such trip.")
    if not trip["cancelled"]:
        return view(ctx, trip, actor, detail=True)
    if ctx.started(trip):
        raise Refused(409, "This trip's start time has passed, so it can't be put back on.")
    ctx.run("UPDATE trips SET cancelled = 0, cancel_reason = '' WHERE id = ?", trip_id)
    # Anyone told of a free place before the cancellation needs telling again.
    ctx.run("UPDATE bookings SET told_free = 0 WHERE trip_id = ?", trip_id)
    ctx.log("trip_reopen", actor["id"], trip_id=trip_id)
    ctx.mailer.withdraw(ctx.conn, trip_id, ("trip_cancelled",))
    _email_everyone_booked(ctx, ctx.trip(trip_id), "reopened")
    waitlist.settle(ctx, trip_id)   # e.g. someone was removed while it was off
    return view(ctx, ctx.trip(trip_id), actor, detail=True)


def _email_everyone_booked(ctx, trip, kind):
    for booking in ctx.all("SELECT * FROM bookings WHERE trip_id = ? ORDER BY id", trip["id"]):
        ctx.email(ctx.member(booking["member_id"]), kind, trip)


def listing(ctx, viewer, include_past):
    rows = ctx.all("SELECT * FROM trips WHERE ? OR starts_at > ? ORDER BY starts_at, id",
                   include_past, clock.stamp(ctx.now))
    return {"trips": [view(ctx, trip, viewer) for trip in rows]}


def booked(ctx, viewer):
    """The trips still to come that `viewer` has a booking on, soonest first."""
    rows = ctx.all("SELECT t.* FROM trips t JOIN bookings b ON b.trip_id = t.id"
                   " WHERE b.member_id = ? AND t.cancelled = 0 AND t.starts_at > ?"
                   " ORDER BY t.starts_at, t.id", viewer["id"], clock.stamp(ctx.now))
    result = []
    for trip in rows:
        entry = {key: trip[key] for key in ("id", "title", "starts_at", "meeting_point")}
        entry["status"] = _mine(ctx, trip, viewer["id"])["status"]
        if entry["status"] != "going":
            booking = waitlist.booking_of(ctx, trip["id"], viewer["id"])
            entry["position"] = waitlist.position(ctx, booking)
        result.append(entry)
    return {"trips": result}


def show(ctx, trip_id, viewer):
    trip = ctx.trip(trip_id)
    if trip is None:
        raise Refused(404, "There is no such trip.")
    return view(ctx, trip, viewer, detail=True)


def export(ctx):
    """Every trip and its settings, with nothing about members."""
    columns = ("id", "title", "starts_at", "places", "reserve_limit", "description",
               "meeting_point", "cancelled", "cancel_reason")
    return {"trips": [dict({c: trip[c] for c in columns}, cancelled=bool(trip["cancelled"]))
                      for trip in ctx.all("SELECT * FROM trips ORDER BY id")]}


def short_name(member):
    """"Mary O." - what other members may see."""
    words = member["name"].split()
    if member["erased"] or len(words) < 2:
        return member["name"]
    return f"{words[0]} {words[-1][0]}."


def view(ctx, trip, viewer, detail=False):
    """A trip as `viewer` may see it. Phone numbers and full names are for
    organisers only."""
    result = {
        "id": trip["id"], "title": trip["title"], "starts_at": trip["starts_at"],
        "places": trip["places"], "places_taken": waitlist.taken(ctx, trip["id"]),
        "reserve_limit": trip["reserve_limit"],
        "description": trip["description"], "meeting_point": trip["meeting_point"],
        "cancelled": bool(trip["cancelled"]),
        "cancel_reason": trip["cancel_reason"],
        "contacts": [{"member_id": r["id"], "name": r["name"]} for r in ctx.all(
            "SELECT m.id, m.name FROM contacts c JOIN members m ON m.id = c.member_id"
            " WHERE c.trip_id = ? ORDER BY m.id", trip["id"])],
        "me": _mine(ctx, trip, viewer["id"]),
    }
    people = ctx.all(
        "SELECT b.*, m.name, m.phone, m.erased FROM bookings b JOIN members m ON m.id = b.member_id"
        " WHERE b.trip_id = ? ORDER BY b.id", trip["id"])
    queue = [p for p in people if p["status"] == "waiting"]
    going = [p for p in people if p["status"] == "going"]
    if viewer["organiser"]:
        result["waiting_count"] = sum(waitlist.size(p) for p in queue)
        if detail:
            def entry(p):
                return {"member_id": p["member_id"], "name": p["name"], "phone": p["phone"],
                        "guest_name": p["guest_name"]}
            result["going"] = [entry(p) for p in going]
            result["waiting"] = [dict(entry(p), offer_expires_at=p["offer_expires_at"])
                                 for p in queue]
    elif detail and result["me"]["status"] == "going":
        result["going"] = [
            {"name": short_name(p) + (" + guest" if p["guest_name"] is not None else "")}
            for p in going if p["member_id"] != viewer["id"]]
    return result


def _mine(ctx, trip, member_id):
    mine = {"status": "none", "guest_name": None, "offer_expires_at": None, "can_accept": False}
    booking = waitlist.booking_of(ctx, trip["id"], member_id)
    if booking is None:
        return mine
    mine["guest_name"] = booking["guest_name"]
    mine["can_accept"] = bookings.can_accept(ctx, trip, booking)
    if booking["status"] == "going":
        mine["status"] = "going"
    elif mine["can_accept"]:
        mine["status"] = "offered"
        mine["offer_expires_at"] = booking["offer_expires_at"]
    else:
        mine["status"] = "waiting"
        mine["position"] = waitlist.position(ctx, booking)
    return mine
