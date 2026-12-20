"""Setting up, changing, cancelling, reopening and showing trips."""
from . import bookings, notices, places
from .errors import bad_input, conflict


def _check_future(ctx, starts_at):
    if starts_at <= ctx.now:
        raise bad_input("The start of a trip must be in the future.")


def create(ctx, actor_id, fields):
    _check_future(ctx, fields["starts_at"])
    trip_id = ctx.run(
        "INSERT INTO trips (title, description, meeting_point, starts_at, places,"
        " reserve_limit) VALUES (?,?,?,?,?,?)",
        fields["title"], fields.get("description", ""), fields.get("meeting_point", ""),
        fields["starts_at"], fields["places"], fields.get("reserve_limit")).lastrowid
    ctx.run("INSERT INTO trip_contacts VALUES (?,?)", trip_id, actor_id)
    ctx.record(actor_id, "trip_create", trip_id=trip_id)
    return trip_id


def copy(ctx, actor_id, trip_id, starts_at):
    """Set up a new trip like an earlier one, with nobody booked on it."""
    old = bookings.get_trip(ctx, trip_id)
    _check_future(ctx, starts_at)
    new_id = create(ctx, actor_id, {
        "title": old["title"], "description": old["description"],
        "meeting_point": old["meeting_point"], "starts_at": starts_at,
        "places": old["places"], "reserve_limit": old["reserve_limit"]})
    # The original's contacts replace the copier, who `create` lists by default.
    ctx.run("DELETE FROM trip_contacts WHERE trip_id=?", new_id)
    ctx.run("INSERT INTO trip_contacts SELECT ?, member_id FROM trip_contacts WHERE trip_id=?",
            new_id, trip_id)
    return new_id


def update(ctx, actor_id, trip_id, fields):
    trip = bookings.get_trip(ctx, trip_id)
    if trip["cancelled"]:
        raise conflict("A cancelled trip can't be changed. Please reopen it first, or create a new one.")
    if places.has_started(ctx, trip) and {"title", "starts_at", "places"} & set(fields):
        raise conflict("This trip has already started, so its title, time and places "
                       "can't be changed.")
    moved = "starts_at" in fields and fields["starts_at"] != trip["starts_at"]
    if moved:
        _check_future(ctx, fields["starts_at"])
    if "contacts" in fields:
        for member_id in fields["contacts"]:
            if not ctx.one("SELECT 1 FROM members WHERE id=? AND active=1 AND organiser=1",
                           member_id):
                raise bad_input("Only current organisers can be contacts for a trip.")
        ctx.run("DELETE FROM trip_contacts WHERE trip_id=?", trip_id)
        for member_id in set(fields["contacts"]):
            ctx.run("INSERT INTO trip_contacts VALUES (?,?)", trip_id, member_id)
    for column in ("title", "description", "meeting_point", "starts_at", "places",
                   "reserve_limit"):
        if column in fields:
            # The column names come from the fixed list above.
            ctx.run("UPDATE trips SET %s=? WHERE id=?" % column, fields[column], trip_id)
    ctx.record(actor_id, "trip_update", trip_id=trip_id)

    if moved:
        notices.discard(ctx, trip_id, kinds=("reminder", "trip_changed"))
        ctx.run("UPDATE trips SET schedule_version=schedule_version+1 WHERE id=?", trip_id)
    trip = bookings.get_trip(ctx, trip_id)
    if moved:
        for row in ctx.all("SELECT * FROM bookings WHERE trip_id=?", trip_id):
            notices.about_trip(ctx, "trip_changed", trip, row["member_id"], row["guest_name"])
    places.allocate(ctx, trip)
    places.send_reminders(ctx, trip)


def cancel(ctx, actor_id, trip_id, reason):
    trip = bookings.get_trip(ctx, trip_id)
    if trip["cancelled"]:
        raise conflict("This trip has already been cancelled.")
    if places.has_started(ctx, trip):
        raise conflict("This trip has already started, so it can't be cancelled.")
    ctx.run("UPDATE trips SET cancelled=1, cancel_reason=? WHERE id=?", reason, trip_id)
    notices.discard(ctx, trip_id,
                    kinds=("reminder", "offer", "place_free", "trip_changed", "promoted", "reopened"))
    ctx.record(actor_id, "trip_cancel", trip_id=trip_id)
    trip = bookings.get_trip(ctx, trip_id)
    places.allocate(ctx, trip)  # Withdraws any offers.
    for row in ctx.all("SELECT * FROM bookings WHERE trip_id=?", trip_id):
        notices.about_trip(ctx, "trip_cancelled", trip, row["member_id"], row["guest_name"],
                           reason=reason or "none given")


def reopen(ctx, actor_id, trip_id):
    """Put a cancelled trip back on, with its bookings as they were."""
    trip = bookings.get_trip(ctx, trip_id)
    if not trip["cancelled"]:
        return
    if places.has_started(ctx, trip):
        raise conflict("This trip's start time has passed, so it can't be reopened.")
    ctx.run("UPDATE trips SET cancelled=0, cancel_reason='' WHERE id=?", trip_id)
    notices.discard(ctx, trip_id, kinds=("trip_cancelled",))  # No longer true if unsent.
    # Anyone removed from the club in the meantime does not come back.
    ctx.run("DELETE FROM bookings WHERE trip_id=? AND member_id IN"
            " (SELECT id FROM members WHERE active=0)", trip_id)
    ctx.record(actor_id, "trip_reopen", trip_id=trip_id)
    trip = bookings.get_trip(ctx, trip_id)
    for row in ctx.all("SELECT * FROM bookings WHERE trip_id=? ORDER BY id", trip_id):
        notices.about_trip(ctx, "reopened", trip, row["member_id"], row["guest_name"])
    places.allocate(ctx, trip)
    places.send_reminders(ctx, trip)


def short_name(name):
    """"Mary Olsen" becomes "Mary O."; a single word is left alone."""
    words = name.split()
    return words[0] if len(words) == 1 else "%s %s." % (words[0], words[-1][0])


def _me(ctx, trip, booking):
    me = {"status": "none", "position": None, "guest_name": None,
          "offer_expires_at": None, "can_accept": False}
    if booking:
        me["guest_name"] = booking["guest_name"]
        if booking["status"] == "going":
            me["status"] = "going"
        else:
            me["position"] = bookings.position(ctx, booking)
            me["status"] = "offered" if booking["offer_kind"] else "waiting"
            me["offer_expires_at"] = booking["offer_expires_at"]
            me["can_accept"] = bool(booking["offer_kind"]) and places.free(ctx, trip) > 0
    return me


def view(ctx, trip, viewer):
    """A trip as `viewer` may see it. Phone numbers are for organisers only."""
    rows = ctx.all(
        "SELECT b.*, m.name, m.phone FROM bookings b JOIN members m ON m.id=b.member_id"
        " WHERE b.trip_id=? ORDER BY b.id", trip["id"])
    mine = next((row for row in rows if row["member_id"] == viewer["id"]), None)
    going = [row for row in rows if row["status"] == "going"]
    queue = [row for row in rows if row["status"] == "waiting"]
    contacts = ctx.all(
        "SELECT m.id, m.name FROM trip_contacts c JOIN members m ON m.id=c.member_id"
        " WHERE c.trip_id=? ORDER BY m.id", trip["id"])
    result = {
        "id": trip["id"],
        "title": trip["title"],
        "description": trip["description"],
        "meeting_point": trip["meeting_point"],
        "starts_at": trip["starts_at"],
        "places": trip["places"],
        "reserve_limit": trip["reserve_limit"],
        "places_taken": places.taken(ctx, trip["id"]),
        "cancelled": bool(trip["cancelled"]),
        "cancel_reason": trip["cancel_reason"],
        "contacts": [{"member_id": c["id"], "name": c["name"]} for c in contacts],
        "me": _me(ctx, trip, mine),
    }
    if viewer["organiser"]:
        def person(row):
            return {"member_id": row["member_id"], "name": row["name"],
                    "phone": row["phone"], "guest_name": row["guest_name"]}
        result["going"] = [person(row) for row in going]
        result["waiting"] = [{**person(row), "offer_expires_at": row["offer_expires_at"]}
                             for row in queue]
        result["waiting_count"] = sum(places.size(row) for row in queue)
    elif mine and mine["status"] == "going":
        result["going"] = [
            {"name": short_name(row["name"]) + (" + guest" if row["guest_name"] else "")}
            for row in going if row["member_id"] != viewer["id"]]
    return result


def mine(ctx, viewer):
    """Upcoming trips, not cancelled, that `viewer` is booked on, soonest first."""
    rows = ctx.all(
        "SELECT t.* FROM trips t JOIN bookings b ON b.trip_id=t.id"
        " WHERE b.member_id=? AND t.cancelled=0 AND t.starts_at > ?"
        " ORDER BY t.starts_at, t.id", viewer["id"], ctx.now)
    result = []
    for trip in rows:
        booking = ctx.one("SELECT * FROM bookings WHERE trip_id=? AND member_id=?",
                          trip["id"], viewer["id"])
        me = _me(ctx, trip, booking)
        entry = {key: trip[key] for key in ("id", "title", "starts_at", "meeting_point")}
        entry["status"] = me["status"]
        if me["status"] != "going":
            entry["position"] = me["position"]
        result.append(entry)
    return result


def listing(ctx, viewer, include_past):
    rows = ctx.all("SELECT * FROM trips WHERE ? OR starts_at > ? ORDER BY starts_at, id",
                   int(include_past), ctx.now)
    return [view(ctx, trip, viewer) for trip in rows]


def stats(ctx):
    """The committee's numbers: members now, and trips still to come."""
    upcoming = ctx.all("SELECT * FROM trips WHERE cancelled=0 AND starts_at > ?", ctx.now)
    return {
        "members": ctx.one("SELECT COUNT(*) FROM members WHERE active=1")[0],
        "upcoming_trips": len(upcoming),
        "places": sum(trip["places"] for trip in upcoming),
        "places_taken": sum(places.taken(ctx, trip["id"]) for trip in upcoming),
        "waiting": sum(len(places.waiting(ctx, trip["id"])) for trip in upcoming),
    }
