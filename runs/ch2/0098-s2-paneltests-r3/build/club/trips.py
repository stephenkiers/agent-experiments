"""Setting up, changing, cancelling and showing trips."""
from . import clock, places, validate
from .bookings import open_trip
from .context import FORMER
from .errors import Invalid


def _title(value):
    return validate.text(value, "A trip needs a title.")


def _start(ctx, value):
    try:
        stamp = clock.parse(value)
    except (ValueError, TypeError, AttributeError, OverflowError):
        raise Invalid("Give the start time like 2027-05-01T08:00:00Z.")
    if stamp <= ctx.now:
        raise Invalid("A trip's start time must be in the future.")
    return stamp


def _set_contacts(ctx, trip_id, ids):
    if not isinstance(ids, list):
        raise Invalid("contacts must be a list of organisers' ids.")
    for member_id in ids:
        member = ctx.member(member_id)
        if not (member["active"] and member["organiser"]):
            raise Invalid("Only current organisers can be a trip's contacts.")
    ctx.run("DELETE FROM contacts WHERE trip_id = ?", trip_id)
    for member_id in set(ids):
        ctx.run("INSERT INTO contacts VALUES (?, ?)", trip_id, member_id)


def create(ctx, actor, body):
    title = _title(body.get("title"))
    starts_at = _start(ctx, body.get("starts_at"))
    number = validate.places(body.get("places"))
    trip_id = ctx.run("INSERT INTO trips (title, starts_at, places) VALUES (?, ?, ?)",
                      title, starts_at, number).lastrowid
    _set_contacts(ctx, trip_id, body.get("contacts", [actor["id"]]))
    ctx.log("trip_created", actor["id"], trip=trip_id,
            title=title, starts_at=clock.iso(starts_at), places=number)
    return trip_id


def update(ctx, actor, trip_id, body):
    validate.known_fields(body, ["title", "starts_at", "places", "contacts"])
    old = open_trip(ctx, trip_id)
    title = _title(body["title"]) if "title" in body else old["title"]
    starts_at = old["starts_at"]
    if "starts_at" in body and body["starts_at"] != clock.iso(old["starts_at"]):
        starts_at = _start(ctx, body["starts_at"])
    number = validate.places(body["places"]) if "places" in body else old["places"]
    moved = starts_at != old["starts_at"]
    free_before = places.free(ctx, old)

    ctx.run("UPDATE trips SET title = ?, starts_at = ?, places = ?, time_version = "
            "time_version + ? WHERE id = ?", title, starts_at, number, int(moved), trip_id)
    if "contacts" in body:
        _set_contacts(ctx, trip_id, body["contacts"])
    ctx.log("trip_updated", actor["id"], trip=trip_id,
            title=title, starts_at=clock.iso(starts_at), places=number)

    places.settle_places(ctx, trip_id)
    trip = ctx.trip(trip_id)
    if moved:
        _tell_new_time(ctx, trip, old["starts_at"])
    if places.free(ctx, trip) > max(free_before, 0):
        places.alert_contacts(ctx, trip_id, "An organiser has changed the trip.")
    places.announce(ctx, trip_id)


def _tell_new_time(ctx, trip, old_start):
    ctx.drop_mail(trip_id=trip["id"], kinds=["reminder"])
    for entry in ctx.all("SELECT * FROM bookings WHERE trip_id = ? ORDER BY id", trip["id"]):
        values = dict(old_when=ctx.local(old_start))
        name = "time_changed"
        if entry["offer_until"]:
            name = "time_changed_offer"
            values["deadline"] = ctx.local(ctx.deadline(trip, entry["offer_until"]))
        ctx.mail(name, entry["member_id"], trip, **values)


def cancel(ctx, actor, trip_id):
    trip = open_trip(ctx, trip_id)
    ctx.run("UPDATE trips SET cancelled = 1 WHERE id = ?", trip_id)
    ctx.run("UPDATE bookings SET offer_until = NULL WHERE trip_id = ?", trip_id)
    ctx.drop_mail(trip_id=trip_id)
    ctx.log("trip_cancelled", actor["id"], trip=trip_id)
    for entry in ctx.all("SELECT member_id FROM bookings WHERE trip_id = ? ORDER BY id", trip_id):
        ctx.mail("cancelled", entry["member_id"], trip)


# -- what people see -------------------------------------------------------

def _short_name(member):
    """'Mary O.' for other members; full names are for organisers only."""
    if member["erased"]:
        return FORMER
    parts = member["name"].split()
    return parts[0] if len(parts) == 1 else "%s %s." % (parts[0], parts[-1][0].upper())


def _full_entry(ctx, entry):
    member = ctx.member(entry["member_id"])
    guest = entry["guest"]
    result = {
        "member_id": member["id"],
        "name": FORMER if member["erased"] else member["name"],
        "phone": member["phone"],
        "guest_name": FORMER if guest == "" else guest,
        "hidden": bool(member["hidden"]),
    }
    if entry["offer_until"]:
        result["offer_expires_at"] = clock.iso(
            ctx.deadline(ctx.trip(entry["trip_id"]), entry["offer_until"]))
    return result


def summary(ctx, trip, viewer):
    result = {
        "id": trip["id"],
        "title": trip["title"],
        "starts_at": clock.iso(trip["starts_at"]),
        "starts_at_local": ctx.local(trip["starts_at"]),
        "places": trip["places"],
        "places_taken": places.taken(ctx, trip["id"]),
        "cancelled": bool(trip["cancelled"]),
    }
    mine = places.booking(ctx, trip["id"], viewer["id"])
    if mine:
        own = {"status": mine["status"], "guest_name": mine["guest"]}
        if mine["status"] == "waiting":
            own["position"] = places.position(ctx, trip["id"], viewer["id"])
        if mine["offer_until"]:
            own["offer_expires_at"] = clock.iso(ctx.deadline(trip, mine["offer_until"]))
        result["my_booking"] = own
    return result


def detail(ctx, trip_id, viewer):
    trip = ctx.trip(trip_id)
    result = summary(ctx, trip, viewer)
    going = ctx.all(
        "SELECT * FROM bookings WHERE trip_id = ? AND status = 'going' ORDER BY id", trip_id)
    if viewer["organiser"]:
        result["going"] = [_full_entry(ctx, e) for e in going]
        result["waiting"] = [_full_entry(ctx, e) for e in places.waiting(ctx, trip_id)]
        result["contacts"] = [{"member_id": c["id"], "name": c["name"]}
                              for c in ctx.contacts(trip_id)]
    elif result.get("my_booking", {}).get("status") == "going":
        result["going"] = []
        for entry in going:
            member = ctx.member(entry["member_id"])
            if not member["hidden"]:
                plus = "" if entry["guest"] is None else " + guest"
                result["going"].append({"name": _short_name(member) + plus})
    return result


def listing(ctx, viewer, include_past):
    rows = ctx.all("SELECT * FROM trips WHERE ? OR starts_at > ? ORDER BY starts_at, id",
                   include_past, ctx.now)
    return [summary(ctx, row, viewer) for row in rows]
