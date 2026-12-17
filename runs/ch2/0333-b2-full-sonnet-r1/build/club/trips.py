"""Setting up, changing, cancelling and showing trips."""
from . import bookings, clock, validate
from .errors import Refused


def create(club, actor, data):
    trip_id = club.db.insert(
        "trips", title=validate.text(data.get("title"), "A title"),
        starts_at=validate.future_time(data.get("starts_at"), club.now()),
        places=validate.number(data.get("places"), "Places"))
    club.db.insert("contacts", trip_id=trip_id, member_id=actor["id"])
    club.record(actor, "trip_created", trip_id)
    return trip_id


def _editable(club, trip_id):
    trip = club.trip(trip_id)
    if trip["cancelled"]:
        raise Refused("trip_cancelled", "This trip has been cancelled.")
    if club.started(trip):
        raise Refused("trip_started", "This trip has already started.")
    return trip


def _contact_ids(club, value):
    if not isinstance(value, list):
        raise validate.invalid("contacts must be a list of organisers' member ids.")
    ids = sorted({validate.number(v, "Each contact") for v in value})
    for member_id in ids:
        member = club.db.one("SELECT * FROM members WHERE id = ?", member_id)
        if member is None or not member["active"] or not member["organiser"]:
            raise validate.invalid(f"Member {member_id} is not an organiser.")
    return ids


def change(club, actor, trip_id, data):
    old = _editable(club, trip_id)
    before = bookings.snapshot(club, old)
    new = dict(old)
    if "title" in data:
        new["title"] = validate.text(data["title"], "A title")
    if "places" in data:
        new["places"] = validate.number(data["places"], "Places")
    moved = False
    if "starts_at" in data:
        # Sending the time a trip already has is not a change.
        new["starts_at"] = validate.future_time(data["starts_at"], club.now())
        moved = new["starts_at"] != old["starts_at"]
    contact_ids = _contact_ids(club, data["contacts"]) if "contacts" in data else None

    club.db.run("UPDATE trips SET title = ?, starts_at = ?, places = ?, time_version = ? WHERE id = ?",
                new["title"], new["starts_at"], new["places"],
                old["time_version"] + moved, trip_id)
    if contact_ids is not None:
        club.db.run("DELETE FROM contacts WHERE trip_id = ?", trip_id)
        for member_id in contact_ids:
            club.db.insert("contacts", trip_id=trip_id, member_id=member_id)
    club.record(actor, "trip_changed", trip_id)

    if moved:
        trip = club.trip(trip_id)
        for row in club.db.all("SELECT member_id FROM bookings WHERE trip_id = ? ORDER BY seq", trip_id):
            club.send_trip_mail("time_changed", club.member(row["member_id"]), trip,
                                status=bookings.status_words(club, trip_id, row["member_id"]))
    bookings.settle(club, trip_id, before)


def cancel(club, actor, trip_id):
    if club.trip(trip_id)["cancelled"]:
        return  # already done
    trip = _editable(club, trip_id)
    club.db.run("UPDATE trips SET cancelled = 1 WHERE id = ?", trip_id)
    club.record(actor, "trip_cancelled", trip_id)
    for row in club.db.all("SELECT member_id FROM bookings WHERE trip_id = ? ORDER BY seq", trip_id):
        club.send_trip_mail("cancelled", club.member(row["member_id"]), trip)


def short_name(name):
    """'Mary Jane Olsen' becomes 'Mary O.'; a single name is left alone."""
    parts = name.split()
    return f"{parts[0]} {parts[-1][0]}." if len(parts) > 1 else name


def listed_name(member, booking):
    """How someone going appears to other members."""
    name = member["name"] if member["erased"] else short_name(member["name"])
    return name + (" + guest" if booking["guest_name"] is not None else "")


def view(club, trip, viewer):
    """A trip as this viewer may see it. Only organisers see full names, phones and the queue."""
    organiser = bool(viewer["organiser"])
    mine = bookings.booking_for(club, trip["id"], viewer["id"])
    going = bookings.listing(club, trip["id"], "going")
    waiting = bookings.listing(club, trip["id"], "waiting")

    if mine is None:
        me = {"status": "none"}
    elif mine["state"] == "going":
        me = {"status": "going"}
    elif bookings.offered(club, trip, mine):
        me = {"status": "offered"}
    else:
        me = {"status": "waiting", "position": bookings.position(club, mine)}

    result = {
        "id": trip["id"],
        "title": trip["title"],
        "starts_at": trip["starts_at"],
        "starts_at_local": club.local(trip["starts_at"]),
        "places": trip["places"],
        "places_taken": sum(bookings.size(b) for b in going),
        "cancelled": bool(trip["cancelled"]),
        "contacts": [{"member_id": m["id"],
                      "name": m["name"] if organiser else short_name(m["name"])}
                     for m in club.contacts(trip["id"])],
        "me": me,
    }

    def full(booking):
        member = club.member(booking["member_id"])
        return {"member_id": member["id"], "name": member["name"], "phone": member["phone"],
                "guest_name": booking["guest_name"]}

    if organiser:
        result["going"] = [full(b) for b in going]
        result["waiting"] = [full(b) for b in waiting]
        result["waiting_count"] = sum(bookings.size(b) for b in waiting)
    elif me["status"] == "going":
        result["going"] = [{"name": listed_name(club.member(b["member_id"]), b)}
                           for b in going if b["member_id"] != viewer["id"]]
    return result


def index(club, viewer, include_past):
    since = "" if include_past else clock.stamp(club.now())
    trips = club.db.all("SELECT * FROM trips WHERE starts_at > ? ORDER BY starts_at, id", since)
    return [view(club, trip, viewer) for trip in trips]
