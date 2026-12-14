"""Setting up trips and showing them."""
from . import bookings, clock, fields, mail
from .errors import Refused


def get(tx, trip_id):
    trip = tx.one("SELECT * FROM trips WHERE id = ?", trip_id)
    if not trip:
        raise Refused(404, "no such trip")
    return trip


def has_started(tx, trip):
    return tx.now >= clock.parse(trip["starts_at"])


def create(tx, body, organiser):
    title = fields.text(body, "title")
    starts_at = fields.future_time(body, "starts_at", tx.now)
    places = fields.whole_number(body.get("places"), "places")
    trip_id = tx.run("INSERT INTO trips (title, starts_at, places) VALUES (?, ?, ?)",
                     title, starts_at, places).lastrowid
    tx.run("INSERT INTO contacts (trip_id, member_id) VALUES (?, ?)", trip_id, organiser["id"])
    return trip_id


def _everyone_on(tx, trip_id):
    return (bookings.with_members(tx, trip_id, "going")
            + bookings.with_members(tx, trip_id, "waiting"))


def change(tx, trip_id, body):
    old = get(tx, trip_id)
    unknown = set(body) - {"title", "starts_at", "places", "contacts"}
    if unknown:
        raise Refused(400, f"cannot change: {', '.join(sorted(unknown))}")
    if old["cancelled"]:
        raise Refused(409, "this trip has been cancelled")
    if has_started(tx, old) and ("starts_at" in body or "places" in body):
        raise Refused(409, "this trip has already started")

    title = fields.text(body, "title") if "title" in body else old["title"]
    places = (fields.whole_number(body["places"], "places") if "places" in body
              else old["places"])
    starts_at = old["starts_at"]
    # Screens may send the whole trip back, so an unchanged time is not a change.
    if "starts_at" in body and body["starts_at"] != old["starts_at"]:
        starts_at = fields.future_time(body, "starts_at", tx.now)
    if "contacts" in body:
        _set_contacts(tx, trip_id, body["contacts"])

    tx.run("UPDATE trips SET title = ?, starts_at = ?, places = ? WHERE id = ?",
           title, starts_at, places, trip_id)
    trip = get(tx, trip_id)

    moved = starts_at != old["starts_at"]
    if moved:
        # Reminders and the empty-place email apply afresh to the new time.
        tx.run("DELETE FROM reminders WHERE trip_id = ?", trip_id)
        tx.run("UPDATE trips SET empty_alerted = 0 WHERE id = ?", trip_id)
        for person in _everyone_on(tx, trip_id):
            mail.rescheduled(tx, person, trip)
    # A later start can also take a trip back out of the late window.
    if places > old["places"] or (moved and not bookings.is_late(tx, trip)):
        bookings.places_freed(tx, trip)


def _set_contacts(tx, trip_id, member_ids):
    if not isinstance(member_ids, list):
        raise Refused(400, "'contacts' must be a list of organiser ids")
    for member_id in member_ids:
        fields.whole_number(member_id, "contacts")
        if not tx.one("SELECT 1 FROM members WHERE id = ? AND active AND organiser", member_id):
            raise Refused(400, f"member {member_id} is not an organiser")
    tx.run("DELETE FROM contacts WHERE trip_id = ?", trip_id)
    for member_id in set(member_ids):
        tx.run("INSERT INTO contacts (trip_id, member_id) VALUES (?, ?)", trip_id, member_id)


def cancel(tx, trip_id):
    trip = get(tx, trip_id)
    if trip["cancelled"]:
        return
    if has_started(tx, trip):
        raise Refused(409, "this trip has already started")
    tx.run("UPDATE trips SET cancelled = 1 WHERE id = ?", trip_id)
    for person in _everyone_on(tx, trip_id):
        mail.cancelled(tx, person, trip)


def _short_name(name):
    """"Mary O'Brien" -> "Mary O.", which is all other members get to see."""
    parts = name.split()
    return f"{parts[0]} {parts[-1][0].upper()}." if len(parts) > 1 else name


def _person(row, full):
    if full:
        entry = {"member_id": row["member_id"], "name": row["name"], "phone": row["phone"]}
        if row["guest_name"]:
            entry["guest_name"] = row["guest_name"]
    else:
        entry = {"name": _short_name(row["name"])}
        if row["guest_name"]:
            entry["guest_name"] = _short_name(row["guest_name"])
    return entry


def _summary(tx, trip, viewer):
    result = {"id": trip["id"], "title": trip["title"], "starts_at": trip["starts_at"],
              "places": trip["places"], "places_taken": bookings.places_taken(tx, trip["id"]),
              "cancelled": bool(trip["cancelled"])}
    mine = bookings.find(tx, trip["id"], viewer["id"])
    if mine:
        result["my_booking"] = dict(bookings.describe(tx, mine), guest_name=mine["guest_name"])
    return result


def show(tx, trip_id, viewer):
    """One trip. What else is included depends on who is asking."""
    trip = get(tx, trip_id)
    result = _summary(tx, trip, viewer)
    going = bookings.with_members(tx, trip_id, "going")
    if viewer["organiser"]:
        result["going"] = [_person(row, full=True) for row in going]
        result["waiting"] = [_person(row, full=True)
                             for row in bookings.with_members(tx, trip_id, "waiting")]
        result["contacts"] = [row["member_id"] for row in tx.all(
            "SELECT member_id FROM contacts WHERE trip_id = ? ORDER BY member_id", trip_id)]
    elif result.get("my_booking", {}).get("status") == "going":
        result["going"] = [_person(row, full=False)
                           for row in going if row["member_id"] != viewer["id"]]
    return result


def listing(tx, viewer, include_past=False):
    after = "" if include_past else clock.to_text(tx.now)
    rows = tx.all("SELECT * FROM trips WHERE starts_at > ? ORDER BY starts_at, id", after)
    return [_summary(tx, trip, viewer) for trip in rows]
