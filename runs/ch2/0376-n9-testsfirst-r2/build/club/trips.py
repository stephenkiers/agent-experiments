"""Setting trips up and looking at them."""
from . import bookings, fields, times
from .errors import Refused, bad


def _starts_at(ctx, value):
    try:
        seconds = times.parse(value)
    except (TypeError, ValueError):
        raise bad("starts_at must be a time like 2027-05-01T08:00:00Z.")
    if seconds >= times.TOO_FAR:
        raise bad("starts_at is too far in the future.")
    if seconds <= ctx.now:
        raise bad("A trip must start in the future.")
    return seconds


def _checked(ctx, body):
    """The trip columns present in a request body, validated."""
    new = {}
    if "title" in body:
        new["title"] = fields.text(body, "title", required=True)
    if "starts_at" in body:
        new["starts_at"] = _starts_at(ctx, body["starts_at"])
    if "places" in body:
        if type(body["places"]) is not int or not 1 <= body["places"] <= 100_000:
            raise bad("places must be a whole number, at least 1.")
        new["places"] = body["places"]
    if "reserve_limit" in body:
        limit = body["reserve_limit"]
        if limit is not None and (type(limit) is not int or not 0 <= limit < 2 ** 62):
            raise bad("reserve_limit must be a whole number, 0 or more, or null for no limit.")
        new["reserve_limit"] = limit
    if "meeting_point" in body:
        new["meeting_point"] = fields.text(body, "meeting_point")
    if "description" in body:
        new["description"] = fields.long_text(body, "description")
    return new


def create(ctx, body):
    missing = [name for name in ("title", "starts_at", "places") if name not in body]
    if missing:
        raise bad(f"A new trip needs: {', '.join(missing)}.")
    new = {"meeting_point": "", "description": "", **_checked(ctx, body)}
    columns = ", ".join(new)                                # names are fixed in _checked
    marks = ",".join("?" * len(new))
    trip_id = ctx.run(f"INSERT INTO trips ({columns}) VALUES ({marks})", *new.values()).lastrowid
    ctx.run("INSERT INTO contacts VALUES (?,?)", trip_id, ctx.user["id"])
    ctx.record("trip_created", trip_id=trip_id)
    return {"id": trip_id}


def copy(ctx, trip_id, body):
    """A new trip like this one (even a past or cancelled one), with nobody booked on it."""
    old = bookings.trip_row(ctx, trip_id)
    if "starts_at" not in body:
        raise bad("A copy needs a new start time: starts_at.")
    new_id = ctx.run("INSERT INTO trips (title, starts_at, places, meeting_point, description, "
                     "reserve_limit) VALUES (?,?,?,?,?,?)", old["title"],
                     _starts_at(ctx, body["starts_at"]), old["places"], old["meeting_point"],
                     old["description"], old["reserve_limit"]).lastrowid
    ctx.run("INSERT INTO contacts SELECT ?, member_id FROM contacts WHERE trip_id=?",
            new_id, trip_id)
    ctx.record("trip_created", trip_id=new_id)
    return {"id": new_id}


def _set_contacts(ctx, trip_id, ids):
    if not isinstance(ids, list) or not all(fields.is_id(i) for i in ids):
        raise bad("contacts must be a list of organisers' member ids.")
    for member_id in ids:
        if not ctx.one("SELECT 1 FROM members WHERE id=? AND active=1 AND organiser=1", member_id):
            raise bad(f"Member {member_id} is not an organiser.")
    ctx.run("DELETE FROM contacts WHERE trip_id=?", trip_id)
    for member_id in set(ids):
        ctx.run("INSERT INTO contacts VALUES (?,?)", trip_id, member_id)


def change(ctx, trip_id, body):
    old = bookings.open_trip(ctx, trip_id)
    new = _checked(ctx, body)
    if "contacts" in body:
        _set_contacts(ctx, trip_id, body["contacts"])
    if new:
        columns = ", ".join(f"{name}=?" for name in new)
        ctx.run(f"UPDATE trips SET {columns} WHERE id=?", *new.values(), trip_id)
    moved = new.get("starts_at", old["starts_at"]) != old["starts_at"]
    if moved:
        trip = bookings.trip_row(ctx, trip_id)
        ctx.run("DELETE FROM reminders WHERE trip_id=?", trip_id)    # remind again for the new date
        ctx.run("UPDATE trips SET offer_alerted=0 WHERE id=?", trip_id)
        was = times.spoken(old["starts_at"], ctx.config["zone"])
        for booking in bookings.going(ctx, trip_id) + bookings.waiting(ctx, trip_id):
            ctx.tell("time_changed", bookings.member_row(ctx, booking["member_id"]), trip,
                     old_starts_at=was)
    if new or "contacts" in body:
        ctx.record("trip_changed", trip_id=trip_id)
        bookings.settle(ctx, trip_id, freed=moved or new.get("places", 0) > old["places"])
    return show(ctx, trip_id)


def cancel(ctx, trip_id, body):
    bookings.open_trip(ctx, trip_id)
    reason = fields.long_text(body, "reason", limit=1000) if body.get("reason") else ""
    ctx.run("UPDATE trips SET cancelled=1, cancel_reason=? WHERE id=?", reason or None, trip_id)
    trip = bookings.trip_row(ctx, trip_id)
    for booking in bookings.going(ctx, trip_id) + bookings.waiting(ctx, trip_id):
        ctx.tell("cancelled", bookings.member_row(ctx, booking["member_id"]), trip,
                 reason=reason or "no reason was given")
    ctx.record("trip_cancelled", trip_id=trip_id)
    _stop_mail(ctx, trip_id, "reopened")
    return {}


def _stop_mail(ctx, trip_id, kind):
    """Don't send news that is no longer true. Any that has failed stays on the failures list."""
    ctx.run("DELETE FROM mail WHERE trip_id=? AND kind=? AND attempts=0", trip_id, kind)
    ctx.run("UPDATE mail SET retrying=0 WHERE trip_id=? AND kind=?", trip_id, kind)


def reopen(ctx, trip_id):
    """Put a cancelled trip back on, with its bookings as they were."""
    trip = bookings.trip_row(ctx, trip_id)
    if not trip["cancelled"]:
        return show(ctx, trip_id)
    if ctx.now >= trip["starts_at"]:
        raise Refused("trip_started", "This trip's start time has passed, so it can't be reopened.")
    # Removed members lose their places (see release_all); this catches any removed before it did.
    ctx.run("DELETE FROM bookings WHERE trip_id=? AND member_id IN "
            "(SELECT id FROM members WHERE active=0)", trip_id)
    # Any late offer was ended by the cancellation, so a place still free is offered afresh.
    ctx.run("UPDATE bookings SET told=0, could=0 WHERE trip_id=?", trip_id)
    ctx.run("UPDATE trips SET cancelled=0, cancel_reason=NULL, offer_since=NULL, offer_alerted=0 "
            "WHERE id=?", trip_id)
    _stop_mail(ctx, trip_id, "cancelled")
    _stop_mail(ctx, trip_id, "place_offered")
    trip = bookings.trip_row(ctx, trip_id)
    for booking in bookings.going(ctx, trip_id) + bookings.waiting(ctx, trip_id):
        ctx.tell("reopened", bookings.member_row(ctx, booking["member_id"]), trip)
    ctx.record("trip_reopened", trip_id=trip_id)
    bookings.settle(ctx, trip_id)
    return show(ctx, trip_id)


def _summary(ctx, trip):
    """A trip as everyone sees it, including the caller's own place in it."""
    booking = bookings.booking_of(ctx, trip["id"], ctx.user["id"])
    me = {"status": "none"}
    if booking:
        me["status"] = booking["status"]
        if booking["status"] == "waiting":
            me["position"] = bookings.position(ctx, booking)
            if bookings.can_accept(ctx, trip, booking):
                me["status"] = "offered"
        if booking["guest_name"]:
            me["guest_name"] = booking["guest_name"]
    return {"id": trip["id"], "title": trip["title"], "starts_at": times.iso(trip["starts_at"]),
            "places": trip["places"], "places_taken": bookings.taken(ctx, trip["id"]),
            "reserve_limit": trip["reserve_limit"],
            "meeting_point": trip["meeting_point"], "description": trip["description"],
            "contacts": [c["id"] for c in ctx.contacts(trip["id"])],
            "cancelled": bool(trip["cancelled"]), "cancel_reason": trip["cancel_reason"], "me": me}


def listing(ctx, include_past):
    rows = ctx.all("SELECT * FROM trips WHERE ? OR starts_at>? ORDER BY starts_at, id",
                   include_past, ctx.now)
    return {"trips": [_summary(ctx, trip) for trip in rows]}


def mine(ctx):
    """The trips still to come that the caller has a booking on."""
    rows = ctx.all("SELECT t.* FROM trips t JOIN bookings b ON b.trip_id=t.id "
                   "WHERE b.member_id=? AND t.cancelled=0 AND t.starts_at>? "
                   "ORDER BY t.starts_at, t.id", ctx.user["id"], ctx.now)
    result = []
    for trip in rows:
        summary = _summary(ctx, trip)
        entry = {key: summary[key] for key in ("id", "title", "starts_at", "meeting_point")}
        entry["status"] = summary["me"]["status"]
        if "position" in summary["me"]:
            entry["position"] = summary["me"]["position"]
        result.append(entry)
    return {"trips": result}


def stats(ctx):
    """The committee's numbers. "Upcoming" means not started and not cancelled."""
    upcoming = ctx.all("SELECT * FROM trips WHERE cancelled=0 AND starts_at>?", ctx.now)
    return {"members": ctx.one("SELECT COUNT(*) FROM members WHERE active=1")[0],
            "upcoming_trips": len(upcoming),
            "places": sum(trip["places"] for trip in upcoming),
            "places_taken": sum(bookings.taken(ctx, trip["id"]) for trip in upcoming),
            "waiting": sum(len(bookings.waiting(ctx, trip["id"])) for trip in upcoming)}


def short_name(name):
    """"Mary Oakes" -> "Mary O.", as members see each other."""
    if name == "Former member":
        return name
    parts = name.split()
    return f"{parts[0]} {parts[-1][0]}." if len(parts) > 1 else parts[0]


def show(ctx, trip_id):
    trip = bookings.trip_row(ctx, trip_id)
    result = _summary(ctx, trip)
    going = bookings.going(ctx, trip_id)
    if ctx.user["organiser"]:       # full names and phone numbers are for organisers only
        def full(booking):
            member = bookings.member_row(ctx, booking["member_id"])
            return {"member_id": member["id"], "name": member["name"], "phone": member["phone"],
                    "guest_name": booking["guest_name"]}
        result["going"] = [full(b) for b in going]
        result["waiting"] = [full(b) for b in bookings.waiting(ctx, trip_id)]
    elif result["me"]["status"] == "going":
        result["going"] = []
        for booking in going:
            member = bookings.member_row(ctx, booking["member_id"])
            if not member["hidden"]:
                guest = " + guest" if booking["guest_name"] else ""
                result["going"].append({"name": short_name(member["name"]) + guest})
    return result
