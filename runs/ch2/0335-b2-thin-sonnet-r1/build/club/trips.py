"""Setting up, changing, cancelling and looking at trips."""
from . import clock, rules, validate
from .errors import Refused


def _short_name(name):
    """'Mary O'Brien' becomes 'Mary O.', which is all other members may see."""
    words = name.split()
    return words[0] if len(words) == 1 else f"{words[0]} {words[-1][0].upper()}."


def _summary(ctx, trip):
    view = {"id": trip["id"], "title": trip["title"], "starts_at": trip["starts_at"],
            "places": trip["places"],
            "places_taken": rules.places_taken(ctx.db, trip["id"]),
            "cancelled": bool(trip["cancelled"])}
    mine = rules.booking_of(ctx.db, trip["id"], ctx.user["id"])
    if mine:
        view["you"] = {"status": mine["status"], "guest_name": mine["guest_name"]}
        if mine["status"] == "waiting":
            view["you"]["position"] = rules.position(ctx.db, mine)
    return view


def listing(ctx):
    include_past = ctx.query.get("past", "").lower() in ("1", "true", "yes")
    since = "" if include_past else clock.stamp(ctx.now)
    rows = ctx.db.execute(
        "SELECT * FROM trips WHERE starts_at > ? ORDER BY starts_at, id", (since,))
    return 200, {"trips": [_summary(ctx, row) for row in rows.fetchall()]}


def show(ctx, trip_id):
    trip = ctx.trip(trip_id)
    view = _summary(ctx, trip)
    going = rules.bookings(ctx.db, trip_id, "going")
    if ctx.user["organiser"]:
        def person(b):
            return {"member_id": b["member_id"], "name": b["name"],
                    "phone": b["phone"], "guest_name": b["guest_name"]}
        view["going"] = [person(b) for b in going]
        view["waiting"] = [person(b) for b in rules.bookings(ctx.db, trip_id, "waiting")]
        view["contacts"] = [row["member_id"] for row in ctx.db.execute(
            "SELECT member_id FROM contacts WHERE trip_id = ? ORDER BY member_id",
            (trip_id,))]
    elif view.get("you", {}).get("status") == "going":
        view["going"] = [
            {"name": _short_name(name)}
            for b in going if b["member_id"] != ctx.user["id"]
            for name in (b["name"], b["guest_name"]) if name]
    return 200, view


def create(ctx):
    title = validate.text(ctx.body.get("title"), "title")
    starts_at = validate.future_time(ctx.body.get("starts_at"), ctx.now)
    places = validate.places(ctx.body.get("places"))
    trip_id = ctx.db.execute(
        "INSERT INTO trips (title, starts_at, places, seen_free) VALUES (?, ?, ?, ?)",
        (title, starts_at, places, places)).lastrowid
    ctx.db.execute("INSERT INTO contacts VALUES (?, ?)", (trip_id, ctx.user["id"]))
    ctx.settle(trip_id)
    return 201, {"id": trip_id}


def _set_contacts(ctx, trip_id, ids):
    if not isinstance(ids, list):
        raise Refused(400, "contacts must be a list of organiser ids")
    for member_id in ids:
        if not ctx.member(member_id)["organiser"]:
            raise Refused(400, "contacts must all be organisers")
    ctx.db.execute("DELETE FROM contacts WHERE trip_id = ?", (trip_id,))
    ctx.db.executemany("INSERT INTO contacts VALUES (?, ?)",
                       [(trip_id, member_id) for member_id in set(ids)])


def update(ctx, trip_id):
    trip = ctx.trip(trip_id)
    body = ctx.body
    unknown = set(body) - {"title", "starts_at", "places", "contacts"}
    if unknown:
        raise Refused(400, f"cannot change: {', '.join(sorted(unknown))}")
    if trip["cancelled"]:
        raise Refused(409, "this trip is cancelled")
    title, starts_at, places = trip["title"], trip["starts_at"], trip["places"]
    if "title" in body:
        title = validate.text(body["title"], "title")
    if "starts_at" in body or "places" in body:
        if rules.started(trip, ctx.now):
            raise Refused(409, "this trip has already started")
        if "starts_at" in body:
            starts_at = validate.future_time(body["starts_at"], ctx.now)
        if "places" in body:
            places = validate.places(body["places"])
    if "contacts" in body:
        _set_contacts(ctx, trip_id, body["contacts"])
    ctx.db.execute("UPDATE trips SET title = ?, starts_at = ?, places = ? WHERE id = ?",
                   (title, starts_at, places, trip_id))
    # Only a new start time is worth an email; anyone who gains a place from a
    # change in numbers hears about it when the trip is settled.
    if starts_at != trip["starts_at"]:
        changed = ctx.trip(trip_id)
        for booking in rules.bookings(ctx.db, trip_id):
            ctx.mailer.moved(booking, changed, trip["starts_at"])
    ctx.settle(trip_id)
    return 200, {}


def cancel(ctx, trip_id):
    trip = ctx.trip(trip_id)
    if trip["cancelled"]:
        raise Refused(409, "this trip is already cancelled")
    if rules.started(trip, ctx.now):
        raise Refused(409, "this trip has already started")
    ctx.db.execute("UPDATE trips SET cancelled = 1 WHERE id = ?", (trip_id,))
    for booking in rules.bookings(ctx.db, trip_id):
        ctx.mailer.cancelled(booking, trip)
    return 200, {}
