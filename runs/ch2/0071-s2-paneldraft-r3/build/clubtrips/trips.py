"""Trips: setting them up, changing and cancelling them, and showing them."""
from . import bookings, fields
from .clock import iso
from .errors import Refused


def get(tx, trip_id):
    trip = tx.one("SELECT * FROM trips WHERE id = ?", trip_id)
    if not trip:
        raise Refused("There is no such trip.", 404)
    return trip


def _future(tx, value):
    starts_at = fields.moment(value, "starts_at")
    if starts_at <= tx.now:
        raise Refused("A trip can't start in the past.", 400)
    return starts_at


def _set_contacts(tx, trip_id, value):
    if not isinstance(value, list) or any(type(v) is not int or not 0 < v < 10**12 for v in value):
        raise Refused("contacts must be a list of organisers' member ids.", 400)
    for member_id in value:
        if not tx.one("SELECT 1 FROM members WHERE id = ? AND active = 1 AND organiser = 1", member_id):
            raise Refused("Only current organisers can be contacts for a trip.", 400)
    tx.run("DELETE FROM contacts WHERE trip_id = ?", trip_id)
    for member_id in set(value):
        tx.run("INSERT INTO contacts VALUES (?, ?)", trip_id, member_id)


def contact_ids(tx, trip_id):
    return [row[0] for row in tx.all("SELECT member_id FROM contacts WHERE trip_id = ? ORDER BY member_id", trip_id)]


def create(tx, actor, body):
    title = fields.text(body.get("title"), "Title")
    starts_at = _future(tx, body.get("starts_at"))
    places = fields.whole(body.get("places"), "places")
    description = fields.text(body.get("description"), "Description", 5000, required=False, multiline=True)
    trip_id = tx.run("INSERT INTO trips (title, starts_at, places, description) VALUES (?,?,?,?)",
                     title, starts_at, places, description).lastrowid
    _set_contacts(tx, trip_id, body.get("contacts", [actor["id"]]))
    tx.log(actor, "trip_created", trip_id=trip_id,
           details=f"{title}, {tx.clock.short(starts_at)}, {places} places")
    return trip_id


def _open_for_changes(tx, trip):
    if trip["starts_at"] <= tx.now:
        raise Refused("This trip has started, so it can't be changed.")
    if trip["cancelled"]:
        raise Refused("This trip has been cancelled, so it can't be changed. Set up a new one instead.")


def edit(tx, actor, trip_id, body):
    trip = get(tx, trip_id)
    _open_for_changes(tx, trip)
    new = dict(trip)
    if "title" in body:
        new["title"] = fields.text(body["title"], "Title")
    if "starts_at" in body:
        new["starts_at"] = fields.moment(body["starts_at"], "starts_at")
        if new["starts_at"] != trip["starts_at"]:
            _future(tx, body["starts_at"])
            new["schedule"] += 1
    if "places" in body:
        new["places"] = fields.whole(body["places"], "places")
    if "description" in body:
        new["description"] = fields.text(body["description"], "Description", 5000,
                                         required=False, multiline=True)
    details = [f"{key}: {trip[key]} -> {new[key]}" for key in ("title", "places") if trip[key] != new[key]]
    if trip["starts_at"] != new["starts_at"]:
        details.append(f"starts: {tx.clock.short(trip['starts_at'])} -> {tx.clock.short(new['starts_at'])}")
    if trip["description"] != new["description"]:
        details.append("description changed")
    if "contacts" in body:
        before = contact_ids(tx, trip_id)
        _set_contacts(tx, trip_id, body["contacts"])
        if before != contact_ids(tx, trip_id):
            details.append(f"contacts: {before} -> {contact_ids(tx, trip_id)}")
    if not details:
        return
    tx.run("UPDATE trips SET title = ?, starts_at = ?, places = ?, description = ?, schedule = ? WHERE id = ?",
           new["title"], new["starts_at"], new["places"], new["description"], new["schedule"], trip_id)
    tx.log(actor, "trip_changed", trip_id=trip_id, details="; ".join(details))

    changes = []
    if trip["title"] != new["title"]:
        changes.append(f"New name: {new['title']} (it was {trip['title']})")
    if trip["starts_at"] != new["starts_at"]:
        changes.append(f"New time: {tx.clock.long(new['starts_at'])} (it was {tx.clock.long(trip['starts_at'])})")
    places_before = trip["places"]
    trip = get(tx, trip_id)
    if changes:
        bookings.tell_everyone(tx, trip, "trip_changed", changes="\n".join(changes))
    bookings.fill_free_places(tx, trip, announce=new["places"] > places_before)


def cancel(tx, actor, trip_id, body):
    trip = get(tx, trip_id)
    _open_for_changes(tx, trip)
    reason = fields.text(body.get("reason"), "Reason", 1000, required=False, multiline=True)
    tx.run("UPDATE trips SET cancelled = 1, cancel_reason = ? WHERE id = ?", reason, trip_id)
    tx.log(actor, "trip_cancelled", trip_id=trip_id, details=reason)
    bookings.tell_everyone(tx, trip, "cancelled", reason_line=f"\n\nReason: {reason}" if reason else "")


def view(tx, trip, viewer, detail=False):
    """A trip as `viewer` is allowed to see it. Names and phone numbers are guarded here."""
    everyone = bookings.for_trip(tx, trip["id"])
    mine = next((b for b in everyone if b.member_id == viewer["id"]), None)
    shown = {
        "id": trip["id"],
        "title": trip["title"],
        "starts_at": iso(trip["starts_at"]),
        "starts_at_local": tx.clock.short(trip["starts_at"]),
        "places": trip["places"],
        "places_taken": sum(b.size for b in everyone if b.status == "going"),
        "description": trip["description"],
        "cancelled": bool(trip["cancelled"]),
        "cancel_reason": trip["cancel_reason"],
        "contacts": contact_ids(tx, trip["id"]),
        "my_booking": None,
    }
    if mine:
        shown["my_booking"] = {"status": mine.status, "guests": mine.guests,
                               "guest_name": mine.guests[0] if mine.guests else None}
        if mine.status == "waiting":
            shown["my_booking"]["position"] = bookings.position(everyone, mine)
    if not detail:
        return shown
    if viewer["organiser"]:
        for status in ("going", "waiting"):
            shown[status] = [
                {"member_id": b.member_id, "name": b.name, "phone": b.phone,
                 "guest_name": b.guests[0] if b.guests else None, "guests": b.guests}
                for b in everyone if b.status == status]
    elif mine and mine.status == "going":
        shown["going"] = [_short_name(b.name) + (" + guest" if len(b.guests) == 1 else
                          f" + {len(b.guests)} guests" if b.guests else "")
                          for b in everyone if b.status == "going" and b is not mine]
    return shown


def _short_name(name):
    """'Mary O'Brien' -> 'Mary O.'"""
    words = name.split()
    return f"{words[0]} {words[-1][0].upper()}." if len(words) > 1 else name


def listing(tx, viewer, include_past):
    rows = tx.all("SELECT * FROM trips WHERE starts_at > ? ORDER BY starts_at, id",
                  -1 if include_past else tx.now)
    return [view(tx, row, viewer) for row in rows]
