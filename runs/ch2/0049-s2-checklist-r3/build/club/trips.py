"""Setting up, changing, cancelling and showing trips."""
from . import bookings, clock, fields, mail, members
from .errors import Refused, invalid


def get(tx, trip_id):
    trip = tx.one("SELECT * FROM trips WHERE id = ?", trip_id)
    if not trip:
        raise Refused("There is no such trip.", 404)
    return trip


def _starts_at(tx, body):
    """A time given without an offset is club time."""
    try:
        moment = clock.parse(fields.text(body, "starts_at"), tx.config.zone)
    except (ValueError, OverflowError):
        raise invalid("'starts_at' must be a time like 2027-05-01T08:00:00Z")
    if not 2000 <= moment.year <= 9000:
        raise invalid("'starts_at' is out of range")
    if moment <= tx.now:
        raise invalid("'starts_at' must be in the future")
    return clock.stamp(moment)


def _set_contacts(tx, trip_id, ids):
    if not isinstance(ids, list) or not ids:
        raise invalid("'contacts' must be a list of at least one organiser's id")
    ids = {fields.whole_number(i, "contacts", maximum=2**62) for i in ids}
    for member_id in ids:
        if not members.get_active(tx, member_id)["organiser"]:
            raise invalid("Every contact must be an organiser")
    tx.run("DELETE FROM contacts WHERE trip_id = ?", trip_id)
    for member_id in ids:
        tx.run("INSERT INTO contacts VALUES (?, ?)", trip_id, member_id)


def create(tx, actor, body):
    title = fields.text(body, "title")
    starts_at = _starts_at(tx, body)
    places = fields.whole_number(body.get("places"), "places")
    trip_id = tx.run("INSERT INTO trips (title, starts_at, places) VALUES (?, ?, ?)",
                     title, starts_at, places).lastrowid
    _set_contacts(tx, trip_id, body.get("contacts", [actor["id"]]))
    return {"id": trip_id}


def _booked_members(tx, trip_id):
    return tx.all("SELECT m.* FROM bookings b JOIN members m ON m.id = b.member_id "
                  "WHERE b.trip_id = ? AND m.active ORDER BY b.id", trip_id)


def update(tx, trip_id, body):
    """Cutting places never removes anyone; the trip is just over-full."""
    old = get(tx, trip_id)
    if old["cancelled"]:
        raise Refused("This trip has been cancelled. Create a new one instead.")
    if bookings.has_started(tx, old) and ("starts_at" in body or "places" in body):
        raise Refused("This trip has already started.")
    title = fields.text(body, "title") if "title" in body else old["title"]
    starts_at = old["starts_at"]
    if "starts_at" in body:
        starts_at = _starts_at(tx, body)
    places = fields.whole_number(body["places"], "places") if "places" in body else old["places"]
    tx.run("UPDATE trips SET title = ?, starts_at = ?, places = ? WHERE id = ?",
           title, starts_at, places, trip_id)
    if "contacts" in body:
        _set_contacts(tx, trip_id, body["contacts"])

    trip = get(tx, trip_id)
    # People hear about a new name or time; a change in places only matters if it moves them.
    if (title, starts_at) != (old["title"], old["starts_at"]) and not bookings.has_started(tx, trip):
        for member in _booked_members(tx, trip_id):
            mail.trip_changed(tx, member, trip, old["title"], mail.when(tx, old))
    bookings.rebalance(tx, trip, freed=places > old["places"])
    return {}


def cancel(tx, trip_id):
    trip = get(tx, trip_id)
    bookings.require_open(tx, trip)
    tx.run("UPDATE trips SET cancelled = 1 WHERE id = ?", trip_id)
    for member in _booked_members(tx, trip_id):
        mail.trip_cancelled(tx, member, trip)
    return {}


def _summary(tx, viewer, trip):
    contacts = tx.all("SELECT m.id, m.name FROM contacts c JOIN members m ON m.id = c.member_id "
                      "WHERE c.trip_id = ? ORDER BY m.id", trip["id"])
    mine = bookings.find(tx, trip["id"], viewer["id"])
    local = clock.parse(trip["starts_at"]).astimezone(tx.config.zone)
    view = {
        "id": trip["id"],
        "title": trip["title"],
        "starts_at": trip["starts_at"],
        "starts_at_local": local.isoformat(),
        "places": trip["places"],
        "places_taken": bookings.places_taken(tx, trip["id"]),
        "cancelled": bool(trip["cancelled"]),
        "contacts": [c["id"] for c in contacts],
        "contact_names": [c["name"] for c in contacts],
        "my_status": mine["status"] if mine else None,
    }
    if mine:
        view["my_guest_name"] = mine["guest_name"]
        if mine["status"] == "waiting":
            view["my_position"] = bookings.position(tx, mine)
    return view


def list_all(tx, viewer, include_past):
    rows = tx.all("SELECT * FROM trips WHERE ? OR starts_at > ? ORDER BY starts_at, id",
                  include_past, clock.stamp(tx.now))
    return {"trips": [_summary(tx, viewer, trip) for trip in rows]}


def short_name(name):
    """ "Mary Olsen" becomes "Mary O." """
    words = name.split()
    return f"{words[0]} {words[-1][0].upper()}." if len(words) > 1 else " ".join(words)


def show(tx, viewer, trip_id):
    """Organisers see everyone in full. Members with a place see short names of
    the others going. Phone numbers are for organisers only."""
    trip = get(tx, trip_id)
    view = _summary(tx, viewer, trip)
    rows = tx.all("SELECT b.member_id, b.status, b.guest_name, m.name, m.phone FROM bookings b "
                  "JOIN members m ON m.id = b.member_id WHERE b.trip_id = ? ORDER BY b.id", trip_id)
    if viewer["organiser"]:
        for status in ("going", "waiting"):
            view[status] = []
            for row in rows:
                if row["status"] == status:
                    person = {key: row[key] for key in ("member_id", "name", "phone")}
                    if row["guest_name"]:
                        person["guest_name"] = row["guest_name"]
                    view[status].append(person)
    elif view["my_status"] == "going":
        view["going"] = [
            {"name": short_name(name)}
            for row in rows if row["status"] == "going" and row["member_id"] != viewer["id"]
            for name in (row["name"], row["guest_name"]) if name]
    return view
