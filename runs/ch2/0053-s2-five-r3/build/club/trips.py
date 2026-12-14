"""Creating, changing, cancelling and showing trips."""

from . import bookings, clock, emails, validate
from .errors import Refused


def get(tx, trip_id):
    trip = None
    if trip_id < 2**63:
        trip = tx.one("SELECT * FROM trips WHERE id = ?", trip_id)
    if not trip:
        raise Refused(404, "No such trip")
    return trip


def has_started(tx, trip):
    return tx.now >= clock.parse(trip["starts_at"])


def require_open(tx, trip):
    """Refuse changes to a trip that is cancelled or has started."""
    if trip["cancelled"]:
        raise Refused(409, "This trip has been cancelled")
    if has_started(tx, trip):
        raise Refused(409, "This trip has started")


def _set_contacts(tx, trip_id, member_ids):
    if not isinstance(member_ids, list) or not member_ids:
        raise Refused(400, "contacts must be a list of organisers' member ids")
    for member_id in member_ids:
        ok = type(member_id) is int and 0 < member_id < 2**63 and tx.one(
            "SELECT 1 FROM members WHERE id = ? AND active AND organiser", member_id
        )
        if not ok:
            raise Refused(400, "Every trip contact must be an organiser")
    tx.execute("DELETE FROM trip_contacts WHERE trip_id = ?", trip_id)
    for member_id in set(member_ids):
        tx.execute("INSERT INTO trip_contacts VALUES (?, ?)", trip_id, member_id)


def contacts(tx, trip_id):
    return tx.all(
        "SELECT m.* FROM trip_contacts c JOIN members m ON m.id = c.member_id "
        "WHERE c.trip_id = ? AND m.active AND m.organiser ORDER BY m.id",
        trip_id,
    )


def create(tx, organiser, body):
    title = validate.text(body.get("title"), "title")
    starts_at = validate.future_time(body.get("starts_at"), "starts_at", tx.now)
    places = validate.whole_number(body.get("places"), "places")
    trip_id = tx.execute(
        "INSERT INTO trips (title, starts_at, places) VALUES (?, ?, ?)", title, starts_at, places
    ).lastrowid
    _set_contacts(tx, trip_id, body.get("contacts", [organiser["id"]]))
    return trip_id


def update(tx, trip_id, body):
    validate.only_fields(body, ("title", "starts_at", "places", "contacts"))
    trip = get(tx, trip_id)
    if trip["cancelled"]:
        raise Refused(409, "This trip has been cancelled")
    if has_started(tx, trip) and ("starts_at" in body or "places" in body):
        raise Refused(409, "This trip has started, so its date and places are fixed")

    title, starts_at, places = trip["title"], trip["starts_at"], trip["places"]
    if "title" in body:
        title = validate.text(body["title"], "title")
    if "starts_at" in body:
        starts_at = validate.future_time(body["starts_at"], "starts_at", tx.now)
    if "places" in body:
        places = validate.whole_number(body["places"], "places")
    if "contacts" in body:
        _set_contacts(tx, trip_id, body["contacts"])
    tx.execute(
        "UPDATE trips SET title = ?, starts_at = ?, places = ? WHERE id = ?",
        title, starts_at, places, trip_id,
    )

    moved = starts_at != trip["starts_at"]
    if moved:
        old_date = emails.when(tx.config, clock.parse(trip["starts_at"]))
        new_date = emails.when(tx.config, clock.parse(starts_at))
        for person in bookings.on_trip(tx, trip_id):
            tx.send(person["email"], emails.date_changed(title, old_date, new_date))
    bookings.fill_places(tx, trip_id, new_vacancy=places > trip["places"])


def cancel(tx, trip_id):
    trip = get(tx, trip_id)
    require_open(tx, trip)
    tx.execute("UPDATE trips SET cancelled = 1 WHERE id = ?", trip_id)
    date = emails.when(tx.config, clock.parse(trip["starts_at"]))
    for person in bookings.on_trip(tx, trip_id):
        tx.send(person["email"], emails.cancelled(trip["title"], date))


def short_name(name):
    """'Mary O'Brien' -> 'Mary O.', the most another member is shown."""
    words = name.split()
    return f"{words[0]} {words[-1][0].upper()}." if len(words) > 1 else name


def summary(tx, trip, viewer):
    people = bookings.on_trip(tx, trip["id"])
    result = {
        "id": trip["id"],
        "title": trip["title"],
        "starts_at": trip["starts_at"],
        "places": trip["places"],
        "places_taken": bookings.places_taken(people),
        "cancelled": bool(trip["cancelled"]),
    }
    mine = next((p for p in people if p["member_id"] == viewer["id"]), None)
    if mine:
        result["your_booking"] = bookings.describe(people, mine)
    return result


def listing(tx, viewer, include_past):
    rows = tx.all("SELECT * FROM trips ORDER BY starts_at, id")
    return [summary(tx, t, viewer) for t in rows if include_past or not has_started(tx, t)]


def detail(tx, trip_id, viewer):
    """One trip, showing as much about people as the viewer may see."""
    trip = get(tx, trip_id)
    result = summary(tx, trip, viewer)
    people = bookings.on_trip(tx, trip_id)
    going = [p for p in people if p["status"] == "going"]

    def for_organiser(person):
        entry = {"member_id": person["member_id"], "name": person["name"], "phone": person["phone"]}
        if person["guest_name"]:
            entry["guest_name"] = person["guest_name"]
        return entry

    if viewer["organiser"]:
        result["going"] = [for_organiser(p) for p in going]
        result["waiting"] = [for_organiser(p) for p in people if p["status"] == "waiting"]
        result["contacts"] = [{"member_id": c["id"], "name": c["name"]} for c in contacts(tx, trip_id)]
        return result

    result["contacts"] = [
        {"member_id": c["id"], "name": short_name(c["name"])} for c in contacts(tx, trip_id)
    ]
    if any(p["member_id"] == viewer["id"] for p in going):
        result["going"] = [
            {"name": short_name(p["name"]), **({"guest": True} if p["guest_name"] else {})}
            for p in going
            if p["member_id"] != viewer["id"]
        ]
    return result
