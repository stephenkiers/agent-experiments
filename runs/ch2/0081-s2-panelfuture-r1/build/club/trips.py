"""Setting up, changing, cancelling and showing trips."""
from . import bookings, clock, mail, validate
from .db import insert, log, update
from .errors import Refused


def get(tx, trip_id):
    trip = tx.one("SELECT * FROM trips WHERE id = ?", trip_id)
    if trip is None:
        raise Refused("There is no such trip.", 404)
    return trip


def create(tx, body, actor_id):
    values = dict(title=validate.text(body.get("title"), "A title", 150),
                  starts_at=validate.future_time(body.get("starts_at"), tx.now),
                  places=validate.number(body.get("places"), "places"))
    trip_id = insert(tx.conn, "trips", **values)
    insert(tx.conn, "contacts", trip_id=trip_id, member_id=actor_id)
    log(tx, actor_id, "trip_created", trip_id, **values)
    return trip_id


def _contact_ids(tx, trip_id):
    return [r["member_id"] for r in
            tx.all("SELECT member_id FROM contacts WHERE trip_id = ? ORDER BY member_id", trip_id)]


def change(tx, trip_id, body, actor_id):
    trip = get(tx, trip_id)
    bookings.require_open(tx, trip)
    values = {}
    if "title" in body:
        values["title"] = validate.text(body["title"], "A title", 150)
    if "starts_at" in body:
        values["starts_at"] = validate.future_time(body["starts_at"], tx.now)
    if "places" in body:
        values["places"] = validate.number(body["places"], "places")
    changes = {k: [trip[k], v] for k, v in values.items() if trip[k] != v}

    if "contacts" in body:
        wanted = body["contacts"]
        if not isinstance(wanted, list) or not all(type(i) is int for i in wanted):
            raise validate.bad("contacts must be a list of organisers' member ids.")
        wanted = sorted(set(wanted))
        for member_id in wanted:
            if not tx.one("SELECT 1 FROM members WHERE id = ? AND active AND organiser",
                          member_id):
                raise validate.bad("Every contact must be an organiser.")
        before = _contact_ids(tx, trip_id)
        if wanted != before:
            changes["contacts"] = [before, wanted]
            tx.run("DELETE FROM contacts WHERE trip_id = ?", trip_id)
            for member_id in wanted:
                insert(tx.conn, "contacts", trip_id=trip_id, member_id=member_id)

    if not changes:
        return
    moved = "starts_at" in changes
    if moved:
        values.update(time_version=trip["time_version"] + 1, offered=0)
    if values:
        update(tx.conn, "trips", trip_id, **values)
    log(tx, actor_id, "trip_changed", trip_id, changes=changes)
    if moved:
        new = get(tx, trip_id)
        old_when = clock.local(trip["starts_at"], tx.config.zone)
        for booking in tx.all("SELECT * FROM bookings WHERE trip_id = ? ORDER BY seq", trip_id):
            mail.about_trip(tx, "time_changed", new, booking["member_id"], booking="booked",
                            old_when=old_when, guest_name=bookings.guest_names(booking))


def cancel(tx, trip_id, actor_id):
    bookings.require_open(tx, get(tx, trip_id))
    update(tx.conn, "trips", trip_id, cancelled=1)
    log(tx, actor_id, "trip_cancelled", trip_id)
    trip = get(tx, trip_id)
    for booking in tx.all("SELECT * FROM bookings WHERE trip_id = ? ORDER BY seq", trip_id):
        mail.about_trip(tx, "cancelled", trip, booking["member_id"],
                        guest_name=bookings.guest_names(booking))


def _short_name(name):
    """First name and initial, e.g. "Mary O." — all that other members may see."""
    words = name.split()
    return words[0] if len(words) == 1 else f"{words[0]} {words[-1][0].upper()}."


def _label(booking):
    guests = bookings.party(booking) - 1
    suffix = "" if not guests else " + guest" if guests == 1 else f" + {guests} guests"
    return _short_name(booking["name"]) + suffix


def summary(tx, trip, viewer):
    mine = bookings.find(tx, trip["id"], viewer["id"])
    return {
        "id": trip["id"], "title": trip["title"], "starts_at": trip["starts_at"],
        "starts_at_local": clock.local(trip["starts_at"], tx.config.zone),
        "places": trip["places"], "places_taken": bookings.places_taken(tx, trip["id"]),
        "cancelled": bool(trip["cancelled"]),
        "you": mine and {**bookings.standing(tx, mine), "guest_name": bookings.guest_names(mine)},
    }


def detail(tx, trip_id, viewer):
    trip = get(tx, trip_id)
    result = summary(tx, trip, viewer)
    if viewer["organiser"]:
        for state in ("going", "waiting"):
            result[state] = [
                {"member_id": b["member_id"], "name": b["name"], "phone": b["phone"],
                 "guest_name": bookings.guest_names(b)}
                for b in bookings.listing(tx, trip_id, state)]
        result["contacts"] = [
            {"member_id": m["id"], "name": m["name"], "email": m["email"]}
            for m in (tx.one("SELECT * FROM members WHERE id = ?", i)
                      for i in _contact_ids(tx, trip_id))]
    elif result["you"] and result["you"]["status"] == "going":
        result["going"] = [_label(b) for b in bookings.listing(tx, trip_id, "going")
                           if b["member_id"] != viewer["id"]]
    return result


def listing(tx, viewer, include_past):
    """Soonest first. Past trips are left out unless asked for; cancelled ones stay."""
    after = "" if include_past else tx.now_text
    rows = tx.all("SELECT * FROM trips WHERE starts_at > ? ORDER BY starts_at, id", after)
    return [summary(tx, trip, viewer) for trip in rows]
