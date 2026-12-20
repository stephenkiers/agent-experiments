"""Setting trips up, and showing them."""
from . import bookings, checks, history, mail, times
from .errors import Refused

FIXED_AT_START = ("title", "starts_at", "places")


def _future_time(ctx, value):
    try:
        moment = times.parse(value)
    except ValueError:
        raise Refused(400, "The start time must look like 2027-05-01T08:00:00Z.")
    if moment <= ctx.now:
        raise Refused(400, "The start time must be in the future.")
    return times.store(moment)


def _fields(ctx, body):
    """The trip fields present in a request, checked."""
    fields = {}
    if "title" in body:
        fields["title"] = checks.text(body["title"], "title")
    if "description" in body:
        fields["description"] = checks.text(body["description"], "description",
                                            required=False, limit=4000, lines=True)
    if "meeting_point" in body:
        value = body["meeting_point"]
        if value is None:  # only an empty text clears it
            raise Refused(400, "The meeting point must be text.")
        fields["meeting_point"] = checks.text(value, "meeting point", required=False)
    if "starts_at" in body:
        fields["starts_at"] = _future_time(ctx, body["starts_at"])
    if "places" in body:
        fields["places"] = checks.whole_number(body["places"], "number of places")
    if "reserve_limit" in body:
        value = body["reserve_limit"]
        if value is not None:  # null means no limit
            value = checks.whole_number(value, "waiting list limit", low=0, high=10**15)
        fields["reserve_limit"] = value
    return fields


def create(ctx, actor, body):
    fields = {"description": "", "meeting_point": "", "reserve_limit": None,
              **_fields(ctx, body)}
    if not {"title", "starts_at", "places"} <= set(fields):
        raise Refused(400, "A trip needs a title, a start time and a number of places.")
    trip_id = ctx.run(
        """INSERT INTO trips (title, description, meeting_point, starts_at, places, reserve_limit)
           VALUES (?, ?, ?, ?, ?, ?)""",
        fields["title"], fields["description"], fields["meeting_point"],
        fields["starts_at"], fields["places"], fields["reserve_limit"]).lastrowid
    ctx.run("INSERT INTO trip_contacts (trip_id, member_id) VALUES (?, ?)", trip_id, actor["id"])
    history.record(ctx, actor["id"], "trip_create", trip_id)
    return {"id": trip_id}


def copy(ctx, actor, trip_id, body):
    """A new trip like an old one, at a new time, with nobody booked on it."""
    trip = bookings.get_trip(ctx, trip_id)
    if body.get("starts_at") in (None, ""):
        raise Refused(400, "Please give the start time for the new trip.")
    starts_at = _future_time(ctx, body["starts_at"])
    new_id = ctx.run(
        """INSERT INTO trips (title, description, meeting_point, starts_at, places, reserve_limit)
           VALUES (?, ?, ?, ?, ?, ?)""",
        trip["title"], trip["description"], trip["meeting_point"],
        starts_at, trip["places"], trip["reserve_limit"]).lastrowid
    ctx.run("""INSERT INTO trip_contacts (trip_id, member_id)
               SELECT ?, member_id FROM trip_contacts WHERE trip_id = ?""", new_id, trip_id)
    history.record(ctx, actor["id"], "trip_create", new_id)
    return {"id": new_id}


def update(ctx, actor, trip_id, body):
    trip = bookings.get_trip(ctx, trip_id)
    if trip["cancelled"]:
        raise Refused(409, "This trip has been cancelled, so it can't be changed.")
    if bookings.has_started(ctx, trip) and any(name in body for name in FIXED_AT_START):
        raise Refused(409, "This trip has already started, so that can't be changed.")
    fields = _fields(ctx, body)
    if "contacts" in body:
        _set_contacts(ctx, trip_id, body["contacts"])
    moved = fields.get("starts_at", trip["starts_at"]) != trip["starts_at"]
    for name, value in fields.items():
        ctx.run(f"UPDATE trips SET {name} = ? WHERE id = ?", value, trip_id)
    history.record(ctx, actor["id"], "trip_update", trip_id)
    if moved:
        ctx.run("UPDATE trips SET schedule = schedule + 1 WHERE id = ?", trip_id)
        ctx.run("DELETE FROM mail WHERE trip_id = ? AND kind = 'reminder'", trip_id)
        changed = bookings.get_trip(ctx, trip_id)
        # A held offer had a deadline for the old date: settle() makes it again.
        ctx.run("UPDATE bookings SET offer_expires_at = NULL WHERE trip_id = ?", trip_id)
        ctx.run("DELETE FROM mail WHERE trip_id = ? AND kind = 'offer'", trip_id)
        ctx.run("UPDATE mail SET expires_at = ? WHERE trip_id = ?", changed["starts_at"], trip_id)
        for member_id in _everyone_on(ctx, trip_id):
            bookings.notify(ctx, "trip_changed", changed, member_id)
    bookings.settle(ctx, trip_id)


def _set_contacts(ctx, trip_id, value):
    if not isinstance(value, list) or not all(type(item) is int for item in value):
        raise Refused(400, "The contacts must be a list of organisers.")
    organisers = {row["id"] for row in ctx.all(
        "SELECT id FROM members WHERE active = 1 AND organiser = 1")}
    if not set(value) <= organisers:
        raise Refused(400, "Only current organisers can be contacts for a trip.")
    ctx.run("DELETE FROM trip_contacts WHERE trip_id = ?", trip_id)
    for member_id in set(value):
        ctx.run("INSERT INTO trip_contacts (trip_id, member_id) VALUES (?, ?)",
                trip_id, member_id)


def _everyone_on(ctx, trip_id):
    return [row["member_id"] for row in ctx.all(
        "SELECT member_id FROM bookings WHERE trip_id = ? ORDER BY seq", trip_id)]


def cancel(ctx, actor, trip_id, body):
    trip = bookings.get_trip(ctx, trip_id)
    if trip["cancelled"]:
        raise Refused(409, "This trip has already been cancelled.")
    if bookings.has_started(ctx, trip):
        raise Refused(409, "This trip has already started, so it can't be cancelled.")
    reason = checks.text(body.get("reason"), "reason", required=False, limit=1000)
    ctx.run("UPDATE trips SET cancelled = 1, cancel_reason = ? WHERE id = ?", reason, trip_id)
    bookings.withdraw_unsent(ctx, trip_id)
    ctx.run("DELETE FROM mail WHERE trip_id = ? AND kind = 'reopened'", trip_id)
    history.record(ctx, actor["id"], "trip_cancel", trip_id)
    trip = bookings.get_trip(ctx, trip_id)
    for member_id in _everyone_on(ctx, trip_id):
        bookings.notify(ctx, "trip_cancelled", trip, member_id, reason=reason)


def reopen(ctx, actor, trip_id):
    """Put a cancelled trip back on, with everyone booked as they were."""
    trip = bookings.get_trip(ctx, trip_id)
    if not trip["cancelled"]:
        return
    if bookings.has_started(ctx, trip):
        raise Refused(409, "This trip's start time has passed, so it can't be reopened.")
    ctx.run("UPDATE trips SET cancelled = 0, cancel_reason = '' WHERE id = ?", trip_id)
    # A cancellation still waiting to be sent must not arrive now.
    ctx.run("DELETE FROM mail WHERE trip_id = ? AND kind = 'trip_cancelled'", trip_id)
    # Offers and late places were announced before the cancellation: settle() does it again.
    ctx.run("UPDATE bookings SET offer_expires_at = NULL, told_free = 0 WHERE trip_id = ?",
            trip_id)
    history.record(ctx, actor["id"], "trip_reopen", trip_id)
    bookings.release_inactive(ctx, actor["id"], trip_id)
    trip = bookings.get_trip(ctx, trip_id)
    for member_id in _everyone_on(ctx, trip_id):
        booking = bookings.get_booking(ctx, trip_id, member_id)
        position = bookings.position(ctx, booking) if booking["state"] == "waiting" else ""
        bookings.notify(ctx, "reopened", trip, member_id, position=position)
    bookings.settle(ctx, trip_id)


# --- showing trips -----------------------------------------------------------

def short_name(name, erased=False):
    """"Mary Jane O'Brien" becomes "Mary O."; a one-word name stays as it is."""
    words = name.split()
    if erased or len(words) < 2:
        return name
    return f"{words[0]} {words[-1][0].upper()}."


def listing(ctx, viewer, include_past):
    if include_past:
        rows = ctx.all("SELECT * FROM trips ORDER BY starts_at, id")
    else:
        rows = ctx.all("SELECT * FROM trips WHERE starts_at > ? ORDER BY starts_at, id",
                       times.store(ctx.now))
    return {"trips": [_summary(ctx, viewer, trip) for trip in rows]}


def _summary(ctx, viewer, trip):
    view = {
        "id": trip["id"],
        "title": trip["title"],
        "description": trip["description"],
        "meeting_point": trip["meeting_point"],
        "starts_at": trip["starts_at"],
        "places": trip["places"],
        "reserve_limit": trip["reserve_limit"],
        "places_taken": bookings.places_taken(ctx, trip["id"]),
        "cancelled": bool(trip["cancelled"]),
        "cancel_reason": trip["cancel_reason"],
        "contacts": [{"member_id": row["id"], "name": row["name"]}
                     for row in mail.contacts(ctx, trip["id"])],
        "me": _me(ctx, trip, viewer["id"]),
    }
    if viewer["organiser"]:
        view["waiting_count"] = sum(bookings.size(b) for b in bookings.waiting(ctx, trip["id"]))
    return view


def _me(ctx, trip, member_id):
    me = {"status": "none", "position": None, "guest_name": None,
          "offer_expires_at": None, "can_accept": False}
    booking = bookings.get_booking(ctx, trip["id"], member_id)
    if booking is None:
        return me
    me["guest_name"] = booking["guest_name"]
    if booking["state"] == "going":
        me["status"] = "going"
    elif bookings.is_offered(ctx, trip, booking):
        # No personal deadline in the late window: first to accept gets it.
        me.update(status="offered", can_accept=True,
                  offer_expires_at=booking["offer_expires_at"])
    else:
        me.update(status="waiting", position=bookings.position(ctx, booking))
    return me


def mine(ctx, viewer):
    """The trips still to come that the viewer is booked on, soonest first."""
    rows = ctx.all(
        """SELECT t.* FROM trips t JOIN bookings b ON b.trip_id = t.id
           WHERE b.member_id = ? AND t.cancelled = 0 AND t.starts_at > ?
           ORDER BY t.starts_at, t.id""", viewer["id"], times.store(ctx.now))
    found = []
    for trip in rows:
        entry = {name: trip[name] for name in ("id", "title", "starts_at", "meeting_point")}
        entry["status"] = _me(ctx, trip, viewer["id"])["status"]
        if entry["status"] != "going":  # "offered" is still in the queue
            booking = bookings.get_booking(ctx, trip["id"], viewer["id"])
            entry["position"] = bookings.position(ctx, booking)
        found.append(entry)
    return {"trips": found}


def detail(ctx, viewer, trip_id):
    trip = bookings.get_trip(ctx, trip_id)
    view = _summary(ctx, viewer, trip)
    rows = ctx.all(
        """SELECT b.*, m.name, m.phone, m.erased FROM bookings b
           JOIN members m ON m.id = b.member_id WHERE b.trip_id = ? ORDER BY b.seq""", trip_id)
    going = [row for row in rows if row["state"] == "going"]
    if viewer["organiser"]:
        def person(row):
            return {"member_id": row["member_id"], "name": row["name"],
                    "phone": row["phone"], "guest_name": row["guest_name"]}

        view["going"] = [person(row) for row in going]
        view["waiting"] = [{**person(row), "offer_expires_at": row["offer_expires_at"]}
                           for row in rows if row["state"] == "waiting"]
    elif view["me"]["status"] == "going":
        view["going"] = [
            {"name": short_name(row["name"], row["erased"])
             + (" + guest" if row["guest_name"] is not None else "")}
            for row in going if row["member_id"] != viewer["id"]]
    return view
